"""Knowledge base and evaluation set for retrieval QA.

Each KB entry is ``{id, question, answer, crop, category, source, url, origin, doc_id}`` and comes from
one of three places (``origin``):

* ``advisory``: one line of a cleaned advisory in ``data/cleaned/docs.jsonl``. The advisory title plays
  the role of the question and the line is the answer, so the id is ``<doc id>#<line number>``. Line
  numbers are stable as long as the cleaned document is unchanged.
* ``kcc``: one row of a Kisan Call Centre style CSV, which the corpus pipeline stores as ``query + answer``
  in the document text and ``query`` in the title.
* ``seed``: a hand-written Q&A from ``data/retrieval/kcc_seed.jsonl``.

``python -m scripts.retrieval`` builds ``data/cleaned/kb.jsonl`` from these.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Optional

from app.config import get_settings
from app.nlp.gazetteer import gazetteer_spans
from app.nlp.hindi_text import normalize, tokenize
from app.nlp.intent_data import INTENTS

KB_FILE = "kb.jsonl"
DOCS_FILE = "docs.jsonl"
SEED_FILE = "kcc_seed.jsonl"
EVAL_FILE = "eval_questions.jsonl"
MIN_CHUNK_CHARS = 10
EVAL_TYPES = ("lexical", "paraphrase", "keyword", "hinglish")


def kb_path() -> Path:
    return get_settings().data_dir / "cleaned" / KB_FILE


def docs_path() -> Path:
    return get_settings().data_dir / "cleaned" / DOCS_FILE


def seed_path() -> Path:
    return get_settings().data_dir / "retrieval" / SEED_FILE


def eval_path() -> Path:
    return get_settings().data_dir / "retrieval" / EVAL_FILE


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path.name} line {number} is not valid JSON: {exc}") from exc
    return rows


def _category(value: Optional[str]) -> str:
    return value if value in INTENTS else "general"


def _crop_in(text: str) -> Optional[str]:
    tokens = tokenize(text)
    for start, end, label in gazetteer_spans(tokens):
        if label == "CROP":
            return " ".join(tokens[start:end])
    return None


def _entry(*, id: str, question: str, answer: str, crop: Optional[str], category: Optional[str],
           source: str, url: Optional[str], origin: str, doc_id: Optional[str]) -> dict[str, Any]:
    return {
        "id": id, "question": normalize(question), "answer": normalize(answer), "crop": crop or None,
        "category": _category(category), "source": source or "unknown", "url": url or None,
        "origin": origin, "doc_id": doc_id,
    }


def _kcc_entry(doc: dict[str, Any]) -> dict[str, Any]:
    title, text = doc["title"].strip(), doc["text"].strip()
    answer = text[len(title):].strip() if text.startswith(title) else text
    crop = (doc.get("meta") or {}).get("crop") or _crop_in(title)
    return _entry(id=doc["id"], question=title, answer=answer or text, crop=crop, category=doc.get("category"),
                  source=doc.get("source"), url=doc.get("url"), origin="kcc", doc_id=doc["id"])


def _advisory_entries(doc: dict[str, Any]) -> list[dict[str, Any]]:
    lines = [line.strip() for line in doc["text"].split("\n")]
    # The first line repeats the title, so it is not an answer. Documents without a title line keep line 0.
    first = 1 if len(lines) > 1 else 0
    # The ' — <source>' suffix that HTML titles carry would otherwise become part of every question.
    question = doc["title"].split(" — ")[0].strip()
    crop = (doc.get("meta") or {}).get("crop") or _crop_in(question)
    entries = []
    for number in range(first, len(lines)):
        if len(lines[number]) < MIN_CHUNK_CHARS:
            continue
        entries.append(_entry(
            id=f"{doc['id']}#{number}", question=question, answer=lines[number], crop=crop,
            category=doc.get("category"), source=doc.get("source"), url=doc.get("url"),
            origin="advisory", doc_id=doc["id"],
        ))
    return entries


def build_kb(docs: list[dict[str, Any]], seed: list[dict[str, Any]]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for doc in docs:
        if doc.get("kind") == "csv":
            entries.append(_kcc_entry(doc))
        else:
            entries.extend(_advisory_entries(doc))
    for row in seed:
        entries.append(_entry(
            id=row["id"], question=row["question"], answer=row["answer"], crop=row.get("crop"),
            category=row.get("category"), source=row.get("source"), url=row.get("url"),
            origin="seed", doc_id=None,
        ))
    counts = Counter(entry["id"] for entry in entries)
    duplicates = sorted(key for key, n in counts.items() if n > 1)
    if duplicates:
        raise ValueError(f"Duplicate knowledge-base ids: {', '.join(duplicates[:5])}")
    return entries


def write_kb(entries: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries), encoding="utf-8")


def load_kb(path: Optional[Path] = None) -> list[dict[str, Any]]:
    path = path or kb_path()
    if not path.exists():
        raise FileNotFoundError(f"Knowledge base not found at {path}")
    entries = read_jsonl(path)
    if not entries:
        raise ValueError(f"{path.name} is empty")
    return entries


def load_eval(kb_ids: set[str], path: Optional[Path] = None) -> list[dict[str, Any]]:
    """Read the evaluation questions and fail loudly if a gold id no longer exists in the KB."""
    path = path or eval_path()
    if not path.exists():
        raise FileNotFoundError(f"Evaluation set not found at {path}")
    rows = read_jsonl(path)
    seen: set[str] = set()
    for row in rows:
        qid = row.get("id")
        if not qid or qid in seen:
            raise ValueError(f"Evaluation question id missing or duplicated: {qid!r}")
        seen.add(qid)
        if not str(row.get("query", "")).strip() or not row.get("gold_ids"):
            raise ValueError(f"{qid}: needs a query and at least one gold id")
        if row.get("type") not in EVAL_TYPES:
            raise ValueError(f"{qid}: type must be one of {EVAL_TYPES}")
        missing = [gold for gold in row["gold_ids"] if gold not in kb_ids]
        if missing:
            raise ValueError(f"{qid}: gold ids not in the knowledge base: {', '.join(missing)}")
    return rows
