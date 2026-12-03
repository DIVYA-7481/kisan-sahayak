"""Runtime NER: trained CRF / transformer models and the annotation tool.

Models are produced by ``python -m scripts.ner train`` and loaded lazily from
``settings.model_dir / "ner"`` (cached by mtime). Annotation endpoints read the
cleaned corpus and read/write ``data/annotated``; they never use mock data.
"""
from __future__ import annotations

import json
import pickle
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

from fastapi import HTTPException
from pydantic import ValidationError

from app.config import get_settings
from app.nlp.gazetteer import suggest_spans
from app.nlp.hindi_text import normalize, tokenize_with_spans
from app.nlp.ner_data import (
    bio_entities,
    corpus_sentences,
    label_counts,
    load_annotations,
    repair_bio,
    validate_record,
    write_annotations,
)
from app.nlp.ner_features import sentence_features
from app.schemas.common import Entity
from app.schemas.ner import (
    AnnotationSpan,
    AnnotationsRequest,
    AnnotationsResponse,
    CorpusSentence,
    NerCompareRequest,
    NerCompareResponse,
    NerDatasetInfo,
    NerMetricsRequest,
    NerMetricsResponse,
    NerModelMetrics,
    NerModelOutput,
    NerRequest,
    NerResponse,
    SaveAnnotationsRequest,
    SaveAnnotationsResponse,
    SentenceAnnotation,
    SentencesRequest,
    SentencesResponse,
    TokenSpan,
)

METRICS_FILE = "ner_metrics.json"
Tagger = Callable[[list[str]], tuple[list[str], list[float]]]


def _http_error(status_code: int, code: str, message: str, **extra: Any) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message, **extra})


def _ner_dir() -> Path:
    return get_settings().model_dir / "ner"


def _not_trained(model: str, path: Path) -> HTTPException:
    return _http_error(
        503, "NER_NOT_TRAINED",
        f"The {model} NER model is not trained. Annotate sentences, then run `python -m scripts.ner train`.",
        model=model, path=str(path),
    )


def _dependency_missing(what: str) -> HTTPException:
    return _http_error(503, "NER_DEPENDENCY_MISSING",
                       f"{what} is not installed. Install backend/requirements-ml.txt.")


@lru_cache(maxsize=2)
def _load_crf(path_str: str, mtime_ns: int) -> Any:
    try:
        import sklearn_crfsuite  # noqa: F401 - needed to unpickle the model
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _dependency_missing("sklearn-crfsuite") from exc
    try:
        with open(path_str, "rb") as handle:
            return pickle.load(handle)
    except Exception as exc:
        raise _http_error(503, "NER_INVALID", f"Could not load the CRF model: {exc}") from exc


@lru_cache(maxsize=1)
def _load_transformer(dir_str: str, mtime_ns: int) -> Any:
    try:
        from app.nlp.ner_transformer import TransformerTagger
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _dependency_missing("PyTorch/transformers") from exc
    try:
        return TransformerTagger.load(Path(dir_str))
    except Exception as exc:
        raise _http_error(503, "NER_INVALID", f"Could not load the transformer model: {exc}") from exc


def _metrics_payload() -> dict[str, Any]:
    path = _ner_dir() / METRICS_FILE
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}


def _tagger(model: str) -> tuple[Tagger, str]:
    directory = _ner_dir()
    if model == "crf":
        path = directory / "crf.pkl"
        if not path.exists():
            raise _not_trained("crf", path)
        crf = _load_crf(str(path), path.stat().st_mtime_ns)
        name = ((_metrics_payload().get("models") or {}).get("crf") or {}).get("model_name") or "CRF"

        def tag_crf(tokens: list[str]) -> tuple[list[str], list[float]]:
            if not tokens:
                return [], []
            features = sentence_features(tokens)
            tags = repair_bio(crf.predict_single(features))
            marginals = crf.predict_marginals_single(features)
            return tags, [float(marginals[i].get(tag, 0.0)) for i, tag in enumerate(tags)]

        return tag_crf, name

    config = directory / "transformer" / "config.json"
    if not config.exists():
        raise _not_trained("transformer", config.parent)
    tagger = _load_transformer(str(config.parent), config.stat().st_mtime_ns)
    return tagger.predict, tagger.base_model or "transformer"


def _entities(text: str, spans: list[tuple[str, int, int]], tags: list[str], scores: list[float]) -> list[Entity]:
    entities = []
    for start, end, label in bio_entities(tags):
        char_start, char_end = spans[start][1], spans[end - 1][2]
        score = sum(scores[start:end]) / (end - start)
        entities.append(Entity(text=text[char_start:char_end], label=label, start=char_start,
                               end=char_end, score=round(min(max(score, 0.0), 1.0), 4)))
    return entities


def predict(req: NerRequest) -> NerResponse:
    text = normalize(req.text)
    spans = tokenize_with_spans(text)
    tokens = [token for token, _, _ in spans]
    tag, name = _tagger(req.model)
    tags, scores = tag(tokens)
    return NerResponse(text=text, model=req.model, model_name=name, tokens=tokens, tags=tags,
                       entities=_entities(text, spans, tags, scores), mock=False)


def compare(req: NerCompareRequest) -> NerCompareResponse:
    text = normalize(req.text)
    spans = tokenize_with_spans(text)
    tokens = [token for token, _, _ in spans]
    outputs = []
    for model in ("crf", "transformer"):
        try:
            tag, name = _tagger(model)
        except HTTPException as exc:
            detail = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
            outputs.append(NerModelOutput(model=model, available=False, error=detail.get("message")))
            continue
        tags, scores = tag(tokens)
        outputs.append(NerModelOutput(model=model, model_name=name, available=True, tags=tags,
                                      entities=_entities(text, spans, tags, scores)))
    available = [output for output in outputs if output.available]
    if not available:
        raise _http_error(503, "NER_NOT_TRAINED", "No NER model is trained yet. Run `python -m scripts.ner train`.")
    agreement = None
    if len(available) == 2 and tokens:
        same = sum(a == b for a, b in zip(available[0].tags, available[1].tags))
        agreement = round(same / len(tokens), 4)
    return NerCompareResponse(text=text, tokens=tokens, outputs=outputs, agreement=agreement, mock=False)


def metrics(req: NerMetricsRequest) -> NerMetricsResponse:
    path = _ner_dir() / METRICS_FILE
    if not path.exists():
        raise _not_trained("crf", path)
    payload = _metrics_payload()
    try:
        models = [
            NerModelMetrics(model=name, **{k: v for k, v in result.items() if k != "available"})
            for name, result in (payload.get("models") or {}).items()
        ]
        return NerMetricsResponse(
            trained_at=payload.get("trained_at"), silver=bool(payload.get("silver")),
            dataset=NerDatasetInfo(**payload["dataset"]), models=models,
            transformer_error=payload.get("transformer_error"), warning=payload.get("warning"), mock=False,
        )
    except (KeyError, TypeError, ValidationError) as exc:
        raise _http_error(503, "NER_INVALID", f"{METRICS_FILE} has an unexpected format: {exc}") from exc


# --------------------------------------------------------------- annotation tool

def _corpus_or_503() -> tuple[dict[str, Any], ...]:
    try:
        return corpus_sentences()
    except FileNotFoundError as exc:
        raise _http_error(
            503, "CORPUS_NOT_BUILT",
            "The cleaned corpus is missing. Run `python -m scripts.corpus build` to create data/cleaned/docs.jsonl.",
            path=str(exc),
        ) from exc


def _to_annotation(record: dict[str, Any]) -> SentenceAnnotation:
    return SentenceAnnotation(
        id=record["id"], text=record["text"], doc_id=record.get("doc_id"),
        spans=[AnnotationSpan(start=s["start"], end=s["end"], label=s["label"]) for s in record.get("spans") or []],
        updated_at=record.get("updated_at"),
    )


def sentences(req: SentencesRequest) -> SentencesResponse:
    corpus = _corpus_or_503()
    saved = load_annotations()
    pool = [s for s in corpus if not (req.only_unannotated and s["id"] in saved)]
    page = []
    for sentence in pool[req.offset:req.offset + req.limit]:
        token_spans = tokenize_with_spans(sentence["text"])
        tokens = [token for token, _, _ in token_spans]
        suggestions = [
            AnnotationSpan(start=token_spans[start][1], end=token_spans[end - 1][2], label=label)
            for start, end, label in suggest_spans(tokens)
        ]
        record = saved.get(sentence["id"])
        page.append(CorpusSentence(
            id=sentence["id"], doc_id=sentence["doc_id"], source=sentence.get("source"),
            category=sentence.get("category"), text=sentence["text"],
            tokens=[TokenSpan(text=t, start=s, end=e) for t, s, e in token_spans],
            suggestions=suggestions,
            annotation=_to_annotation(record) if record else None,
        ))
    return SentencesResponse(total=len(pool), annotated=len(saved), offset=req.offset, sentences=page)


def annotations(req: AnnotationsRequest) -> AnnotationsResponse:
    saved = load_annotations()
    return AnnotationsResponse(
        total=len(saved), annotations=[_to_annotation(record) for record in saved.values()],
        label_counts=label_counts(saved.values()),
    )


def save_annotations(req: SaveAnnotationsRequest) -> SaveAnnotationsResponse:
    validated = [validate_record({**item.model_dump(), "updated_at": None}) for item in req.annotations]
    records = {} if req.replace else load_annotations()
    for record in validated:
        records[record["id"]] = record
    files = write_annotations(records)
    return SaveAnnotationsResponse(saved=len(validated), total=len(records),
                                   label_counts=label_counts(records.values()), files=files)
