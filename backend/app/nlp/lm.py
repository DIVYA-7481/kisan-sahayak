"""Runtime access to the trained language models.

Models are produced by ``python -m scripts.lm`` and loaded lazily from
``settings.model_dir / "lm"``. Loading is cached by file mtime, so retraining
while the API runs is picked up on the next request. The scoring helpers take
any object with ``score``/``next_distribution``/``vocab_set`` so the mock can
reuse them with toy models.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional, Protocol, Sequence

from fastapi import HTTPException
from pydantic import ValidationError

from app.config import get_settings
from app.nlp.hindi_text import normalize, split_sentences
from app.nlp.ngram import EOS, UNK, lm_token_pairs, lm_tokens
from app.schemas.lm import (
    Candidate,
    GenerateRequest,
    GenerateResponse,
    GenerationStep,
    LMCorpusInfo,
    LMResult,
    LossPoint,
    ModelEvaluation,
    PerplexityRequest,
    PerplexityResponse,
    ScoreRequest,
    ScoreResponse,
    TokenScore,
)

META_FILE = "lm_meta.json"
_SENTENCE_END = ("।", "॥", "?", "!", ".")


class LanguageModel(Protocol):
    vocab_set: set[str]

    def score(self, tokens: Sequence[str]) -> list[float]: ...

    def next_distribution(self, history: Sequence[str]) -> list[tuple[str, float]]: ...


def _http_error(status_code: int, code: str, message: str, **extra: Any) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message, **extra})


# ---------------------------------------------------------------- shared scoring

def score_text(model: LanguageModel, text: str) -> list[TokenScore]:
    """Per-token log-probs for every sentence in ``text``, each closed by </s>."""
    scores: list[TokenScore] = []
    for sentence in split_sentences(text):
        pairs = lm_token_pairs(sentence)
        if not pairs:
            continue
        log_probs = model.score([lm for _, lm in pairs])
        for (surface, lm), log_prob in zip(pairs, log_probs):
            scores.append(TokenScore(token=surface, log_prob=round(log_prob, 4), oov=lm not in model.vocab_set))
        scores.append(TokenScore(token=EOS, log_prob=round(log_probs[-1], 4), boundary=True))
    if not scores:
        raise ValueError("Text has no word tokens after normalization.")
    return scores


def summarize_scores(name: str, scores: list[TokenScore]) -> LMResult:
    mean = sum(item.log_prob for item in scores) / len(scores)
    return LMResult(
        model=name,
        perplexity=round(math.exp(-mean), 3),
        avg_log_prob=round(mean, 4),
        num_tokens=len(scores),
        token_scores=scores,
    )


def generate_with(model: LanguageModel, req: GenerateRequest, mock: bool) -> GenerateResponse:
    seed = normalize(req.text)
    sentences = split_sentences(seed)
    # A seed that already ends a sentence asks for the first word of the next one.
    ended = seed.rstrip().endswith(_SENTENCE_END)
    context = [] if ended or not sentences else lm_tokens(sentences[-1])

    def ranked(history: Sequence[str]) -> list[tuple[str, float]]:
        return [(word, prob) for word, prob in model.next_distribution(history) if word != UNK]

    candidates = [
        Candidate(token=word, prob=round(prob, 6), log_prob=round(math.log(prob), 4))
        for word, prob in ranked(context)[:req.top_k]
    ]

    steps: list[GenerationStep] = []
    history = list(context)
    for _ in range(req.num_words):
        options = ranked(history)
        if not options:
            break
        word, prob = options[0]
        steps.append(GenerationStep(token=word, prob=round(prob, 6)))
        if word == EOS:
            break
        history.append(word)

    words = ["।" if step.token == EOS else step.token for step in steps]
    generated = (seed + " " + " ".join(words)).replace(" ।", "।").strip()
    return GenerateResponse(
        seed=seed, model=req.model, context=context, candidates=candidates,
        continuation=steps, generated_text=generated, mock=mock,
    )


def score_with(model: LanguageModel, req: ScoreRequest, mock: bool) -> ScoreResponse:
    text = normalize(req.text)
    scores = score_text(model, text)
    total = sum(item.log_prob for item in scores)
    return ScoreResponse(
        text=text,
        model=req.model,
        tokens=scores,
        perplexity=round(math.exp(-total / len(scores)), 3),
        total_log_prob=round(total, 4),
        avg_log_prob=round(total / len(scores), 4),
        num_tokens=len(scores),
        num_oov=sum(1 for item in scores if item.oov),
        mock=mock,
    )


# ---------------------------------------------------------------- real models

def _lm_dir() -> Path:
    return get_settings().model_dir / "lm"


def _not_trained(path: Path) -> HTTPException:
    return _http_error(
        503, "LM_NOT_TRAINED",
        "Language models are not trained yet. Run `python -m scripts.lm` after building the corpus.",
        path=str(path),
    )


@lru_cache(maxsize=4)
def _read_meta(path_str: str, mtime_ns: int) -> dict[str, Any]:
    try:
        return json.loads(Path(path_str).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise _http_error(503, "LM_INVALID", f"Could not read {META_FILE}: {exc}") from exc


def _meta() -> dict[str, Any]:
    path = _lm_dir() / META_FILE
    if not path.exists():
        raise _not_trained(path)
    return _read_meta(str(path), path.stat().st_mtime_ns)


@lru_cache(maxsize=8)
def _load_model(path_str: str, mtime_ns: int) -> Any:
    path = Path(path_str)
    if path.suffix == ".pt":
        try:
            from app.nlp.neural_lm import NeuralLM
        except ImportError as exc:  # pragma: no cover - depends on the environment
            raise _http_error(
                503, "LM_DEPENDENCY_MISSING",
                "The LSTM language model needs PyTorch. Install backend/requirements-ml.txt.",
            ) from exc
        loader = NeuralLM.load
    else:
        from app.nlp.ngram import NGramLM
        loader = NGramLM.load
    try:
        return loader(path)
    except HTTPException:
        raise
    except Exception as exc:
        raise _http_error(503, "LM_INVALID", f"Could not load {path.name}: {exc}") from exc


def _model(name: str) -> Any:
    meta = _meta()
    filename = (meta.get("models") or {}).get(name)
    if not filename:
        reason = meta.get("neural_error") if name == "lstm" else None
        raise _http_error(
            503, "LM_MODEL_UNAVAILABLE",
            reason or f"The '{name}' model was not produced by the last training run.",
            model=name,
        )
    path = _lm_dir() / filename
    if not path.exists():
        raise _not_trained(path)
    return _load_model(str(path), path.stat().st_mtime_ns)


def _corpus_info(meta: dict[str, Any]) -> Optional[LMCorpusInfo]:
    corpus = meta.get("corpus")
    if not isinstance(corpus, dict):
        return None
    try:
        return LMCorpusInfo(**corpus, trained_at=meta.get("trained_at"))
    except (TypeError, ValidationError):
        return None


def _evaluation(meta: dict[str, Any]) -> tuple[list[ModelEvaluation], list[LossPoint]]:
    try:
        rows = [ModelEvaluation(**row) for row in meta.get("evaluation") or []]
        curve = [LossPoint(**point) for point in meta.get("loss_curve") or []]
    except (TypeError, ValidationError) as exc:
        raise _http_error(503, "LM_INVALID", f"{META_FILE} has an unexpected format: {exc}") from exc
    return rows, curve


def perplexity(req: PerplexityRequest) -> PerplexityResponse:
    meta = _meta()
    evaluation, curve = _evaluation(meta)
    results: list[LMResult] = []
    notes: list[str] = []
    text = normalize(req.text) if req.text else None
    if text:
        for name in dict.fromkeys(req.models):
            try:
                model = _model(name)
            except HTTPException as exc:
                detail = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
                notes.append(f"{name}: {detail.get('message')}")
                continue
            results.append(summarize_scores(name, score_text(model, text)))
        if not results:
            raise _http_error(503, "LM_MODEL_UNAVAILABLE", "None of the requested models is available.",
                              notes=notes)
    return PerplexityResponse(
        text=text, results=results, evaluation=evaluation, loss_curve=curve,
        best_epoch=meta.get("best_epoch"), corpus=_corpus_info(meta), notes=notes, mock=False,
    )


def generate(req: GenerateRequest) -> GenerateResponse:
    return generate_with(_model(req.model), req, mock=False)


def score(req: ScoreRequest) -> ScoreResponse:
    return score_with(_model(req.model), req, mock=False)
