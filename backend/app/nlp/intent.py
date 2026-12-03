"""Runtime intent classification: the trained TF-IDF + LogisticRegression and transformer models.

Models come from ``python -m scripts.intent`` and are loaded lazily from
``settings.model_dir / "intent"`` (cached by mtime, so retraining needs no API restart).
"""
from __future__ import annotations

import json
import pickle
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from pydantic import ValidationError

from app.config import get_settings
from app.nlp.hindi_text import normalize
from app.nlp.intent_data import INTENTS
from app.schemas.intent import (
    IntentMetricsRequest,
    IntentMetricsResponse,
    IntentRequest,
    IntentResponse,
)

METRICS_FILE = "intent_metrics.json"
MAX_KEYWORDS = 5


def _http_error(status_code: int, code: str, message: str, **extra: Any) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message, **extra})


def _intent_dir() -> Path:
    return get_settings().model_dir / "intent"


def _not_trained(model: str, path: Path) -> HTTPException:
    return _http_error(
        503, "INTENT_NOT_TRAINED",
        f"The {model} intent model is not trained. Run `python -m scripts.intent` first.",
        model=model, path=str(path),
    )


def _dependency_missing(what: str) -> HTTPException:
    return _http_error(503, "INTENT_DEPENDENCY_MISSING",
                       f"{what} is not installed. Install backend/requirements-ml.txt.")


@lru_cache(maxsize=2)
def _load_tfidf(path_str: str, mtime_ns: int) -> Any:
    try:
        import sklearn  # noqa: F401 - needed to unpickle the pipeline
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _dependency_missing("scikit-learn") from exc
    try:
        with open(path_str, "rb") as handle:
            return pickle.load(handle)
    except Exception as exc:
        raise _http_error(503, "INTENT_INVALID", f"Could not load the TF-IDF model: {exc}") from exc


@lru_cache(maxsize=1)
def _load_transformer(dir_str: str, mtime_ns: int) -> Any:
    try:
        from app.nlp.intent_transformer import IntentTransformer
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _dependency_missing("PyTorch/transformers") from exc
    try:
        return IntentTransformer.load(Path(dir_str))
    except Exception as exc:
        raise _http_error(503, "INTENT_INVALID", f"Could not load the transformer model: {exc}") from exc


def _metrics_payload() -> dict[str, Any]:
    path = _intent_dir() / METRICS_FILE
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}


def _model_name(key: str, default: str) -> str:
    return ((_metrics_payload().get("models") or {}).get(key) or {}).get("model_name") or default


def _top_features(pipeline: Any, text: str, label: str) -> list[str]:
    """Word n-grams that pushed the prediction towards ``label`` (coefficient x TF-IDF weight)."""
    union, clf = pipeline.named_steps["features"], pipeline.named_steps["clf"]
    word_vectorizer = union.transformer_list[0][1]
    row = word_vectorizer.transform([text])
    if row.nnz == 0:
        return []
    names = word_vectorizer.get_feature_names_out()
    coefficients = clf.coef_[list(clf.classes_).index(label)]
    contributions = [(float(coefficients[i] * row[0, i]), names[i]) for i in row.indices]
    return [name for value, name in sorted(contributions, reverse=True)[:MAX_KEYWORDS] if value > 0]


def _scores_tfidf(text: str) -> tuple[dict[str, float], list[str], str]:
    path = _intent_dir() / "tfidf_lr.pkl"
    if not path.exists():
        raise _not_trained("tfidf_lr", path)
    pipeline = _load_tfidf(str(path), path.stat().st_mtime_ns)
    probs = pipeline.predict_proba([text])[0]
    scores = {str(label): float(p) for label, p in zip(pipeline.classes_, probs)}
    best = max(scores, key=scores.get)
    return scores, _top_features(pipeline, text, best), _model_name("tfidf_lr", "TF-IDF + LogisticRegression")


def _scores_transformer(text: str) -> tuple[dict[str, float], list[str], str]:
    config = _intent_dir() / "transformer" / "config.json"
    if not config.exists():
        raise _not_trained("muril", config.parent)
    tagger = _load_transformer(str(config.parent), config.stat().st_mtime_ns)
    return tagger.predict_proba(text), [], tagger.base_model or "transformer"


def predict(req: IntentRequest) -> IntentResponse:
    text = normalize(req.text)
    scores, keywords, name = (_scores_tfidf if req.model == "tfidf_lr" else _scores_transformer)(text)
    best = max(INTENTS, key=lambda label: scores.get(label, 0.0))
    return IntentResponse(
        text=text, model=req.model, model_name=name, intent=best,
        confidence=round(scores[best], 4),
        scores={label: round(scores.get(label, 0.0), 4) for label in INTENTS},
        matched_keywords=keywords, mock=False,
    )


def metrics(req: IntentMetricsRequest) -> IntentMetricsResponse:
    payload = _metrics_payload()
    if not payload:
        path = _intent_dir() / METRICS_FILE
        raise _http_error(503, "INTENT_NOT_TRAINED",
                          "No intent metrics found. Run `python -m scripts.intent` first.", path=str(path))
    try:
        models = [{"model": key, **value} for key, value in payload["models"].items() if value.get("available", True)]
        return IntentMetricsResponse(
            trained_at=payload.get("trained_at"), dataset=payload["dataset"], models=models,
            transformer_error=payload.get("transformer_error"), warning=payload.get("warning"), mock=False,
        )
    except (KeyError, ValidationError) as exc:
        raise _http_error(503, "INTENT_INVALID", f"intent_metrics.json is invalid: {exc}") from exc
