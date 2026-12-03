"""Runtime scheme finder: the Module 9 TF-IDF retriever over ``data/schemes/schemes.jsonl``.

Each scheme becomes one retrievable passage (question = names + aliases, answer = benefit, eligibility,
documents, how to apply), so Hinglish aliases such as "pm kisan" or "fasal bima" match through the
same word + character n-gram index the Q&A retriever uses.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.config import get_settings
from app.nlp.hindi_text import normalize
from app.nlp.retrieval import TfidfRetriever
from app.schemas.schemes import Scheme, SchemesSearchRequest, SchemesSearchResponse

# Below this cosine the match is only incidental character n-gram overlap. Chosen by eye from ~15 probe
# queries: off-topic ones topped out near 0.12, genuine scheme queries started near 0.14.
MIN_SCORE = 0.13


def schemes_path() -> Path:
    return get_settings().data_dir / "schemes" / "schemes.jsonl"


def _http_error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def _entry(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": record["id"],
        "question": normalize(" ".join([record["name_hi"], record["name_en"], *record["keywords"]])),
        "answer": normalize(" ".join([record["benefit_hi"], *record["eligibility_hi"],
                                      *record["documents_hi"], record["how_to_apply_hi"]])),
        "category": record["category"],
    }


@lru_cache(maxsize=2)
def _load(path_str: str, mtime_ns: int) -> tuple[list[dict[str, Any]], TfidfRetriever]:
    lines = Path(path_str).read_text(encoding="utf-8-sig").splitlines()
    records = [json.loads(line) for line in lines if line.strip()]
    if not records:
        raise ValueError("schemes.jsonl is empty")
    return records, TfidfRetriever([_entry(r) for r in records])


def _index() -> tuple[list[dict[str, Any]], TfidfRetriever]:
    path = schemes_path()
    if not path.exists():
        raise _http_error(503, "SCHEMES_NOT_FOUND", f"Scheme data not found at {path}.")
    try:
        return _load(str(path), path.stat().st_mtime_ns)
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _http_error(503, "SCHEMES_DEPENDENCY_MISSING", "scikit-learn is not installed.") from exc
    except (OSError, ValueError, KeyError) as exc:
        raise _http_error(503, "SCHEMES_INVALID", f"Could not load scheme data: {exc}") from exc


def search(req: SchemesSearchRequest) -> SchemesSearchResponse:
    records, retriever = _index()
    found = retriever.search(normalize(req.query), req.top_k, req.category)
    results = [
        Scheme(**{k: v for k, v in records[row].items() if k != "keywords"}, score=round(score, 4))
        for row, score in found if score >= MIN_SCORE
    ]
    return SchemesSearchResponse(query=req.query, results=results, mock=False)
