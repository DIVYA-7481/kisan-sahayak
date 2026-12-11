"""Runtime scheme finder: the Module 9 TF-IDF retriever over ``data/schemes/schemes.jsonl``.

Each scheme becomes one retrievable passage (question = names + aliases, answer = benefit, eligibility,
documents, how to apply), so Hinglish aliases such as "pm kisan" or "fasal bima" match through the
same word + character n-gram index the Q&A retriever uses.
"""
from __future__ import annotations

import json
import re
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
# A scheme whose own name or keyword appears in the query gets this bonus, plus a little per character of the
# longest matched keyword so specific names ("पीएम-किसान") beat generic shared words ("अनुदान"). Without it,
# a long keyword list dilutes the TF-IDF cosine and generic words ("योजना", "आवेदन") can pick the wrong scheme.
KEYWORD_BONUS = 0.15
KEYWORD_BONUS_PER_CHAR = 0.005


def _keyword_bonus(record: dict[str, Any], query: str) -> float:
    longest = 0
    for keyword in (record["name_en"], *record["keywords"]):
        key = normalize(keyword).casefold()
        if len(key) < 3:
            continue
        # ASCII keywords need word boundaries ("kcc" must not match inside another word); Devanagari phrases
        # are matched as substrings so inflected forms ("बीमा" in "बीमे") still count.
        found = re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", query) if key.isascii() else key in query
        if found:
            longest = max(longest, len(key))
    return KEYWORD_BONUS + KEYWORD_BONUS_PER_CHAR * longest if longest else 0.0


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
    query = normalize(req.query)
    scores = dict(retriever.search(query, len(records), req.category))
    folded = query.casefold()
    for row, record in enumerate(records):
        if req.category is None or record["category"] == req.category:
            bonus = _keyword_bonus(record, folded)
            if bonus:
                scores[row] = min(1.0, scores.get(row, 0.0) + bonus)
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))[: req.top_k]
    results = [
        Scheme(**{k: v for k, v in records[row].items() if k != "keywords"}, score=round(score, 4))
        for row, score in ranked if score >= MIN_SCORE
    ]
    return SchemesSearchResponse(query=req.query, results=results, mock=False)
