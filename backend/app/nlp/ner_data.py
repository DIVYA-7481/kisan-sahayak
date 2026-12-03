"""NER annotation storage and BIO conversion.

The source of truth is ``data/annotated/ner_annotations.jsonl``: one record per
sentence with character spans on the normalized text. Every save regenerates
``ner_bio.jsonl`` ({"id","tokens","tags"}) and ``ner.conll`` (token<TAB>tag,
blank line between sentences) from it, so the three files never disagree.
Spans must align with ``hindi_text`` token boundaries; the annotation UI snaps
selections to whole tokens.
"""
from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

from app.config import get_settings
from app.nlp.hindi_text import is_word_token, normalize, split_sentences, tokenize_with_spans

ENTITY_LABELS = ("CROP", "DISEASE", "SYMPTOM", "PLANT_PART", "PESTICIDE", "FERTILIZER", "LOCATION", "DOSAGE")
ANNOTATIONS_FILE = "ner_annotations.jsonl"
BIO_FILE = "ner_bio.jsonl"
CONLL_FILE = "ner.conll"


def annotated_dir() -> Path:
    return get_settings().data_dir / "annotated"


def docs_path() -> Path:
    return get_settings().data_dir / "cleaned" / "docs.jsonl"


def spans_to_bio(text: str, spans: Iterable[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """Convert character spans to token-level BIO tags. Raises ValueError on misaligned spans."""
    token_spans = tokenize_with_spans(text)
    tokens = [token for token, _, _ in token_spans]
    tags = ["O"] * len(tokens)
    starts = {start: i for i, (_, start, _) in enumerate(token_spans)}
    ends = {end: i for i, (_, _, end) in enumerate(token_spans)}
    for span in sorted(spans, key=lambda item: item["start"]):
        label = span["label"]
        if label not in ENTITY_LABELS:
            raise ValueError(f"Unknown entity label {label!r}.")
        first, last = starts.get(span["start"]), ends.get(span["end"])
        if first is None or last is None or last < first:
            raise ValueError(
                f"Span {span['start']}-{span['end']} ({text[span['start']:span['end']]!r}) does not align "
                "with token boundaries."
            )
        if any(tags[k] != "O" for k in range(first, last + 1)):
            raise ValueError(f"Span {span['start']}-{span['end']} overlaps another entity.")
        tags[first] = f"B-{label}"
        for k in range(first + 1, last + 1):
            tags[k] = f"I-{label}"
    return tokens, tags


def bio_entities(tags: Sequence[str]) -> list[tuple[int, int, str]]:
    """(start, end_exclusive, label) token spans. A stray I- tag starts a new entity."""
    entities: list[tuple[int, int, str]] = []
    start, label = None, None
    for i, tag in enumerate(list(tags) + ["O"]):
        prefix, _, kind = tag.partition("-")
        continues = prefix == "I" and kind == label and start is not None
        if continues:
            continue
        if start is not None:
            entities.append((start, i, label))
            start, label = None, None
        if prefix in ("B", "I"):
            start, label = i, kind
    return entities


def repair_bio(tags: Sequence[str]) -> list[str]:
    """Rewrite I- tags that do not continue an entity of the same type as B-."""
    fixed = []
    previous = "O"
    for tag in tags:
        if tag.startswith("I-") and previous[2:] != tag[2:]:
            tag = "B-" + tag[2:]
        fixed.append(tag)
        previous = tag
    return fixed


def validate_record(record: dict[str, Any]) -> dict[str, Any]:
    text = record["text"]
    if normalize(text) != text:
        raise ValueError(f"Sentence {record['id']!r} is not normalized; use the text returned by /ner/sentences.")
    spans = [
        {"start": int(s["start"]), "end": int(s["end"]), "label": s["label"]}
        for s in record.get("spans") or []
    ]
    spans_to_bio(text, spans)
    return {
        "id": str(record["id"]),
        "doc_id": record.get("doc_id"),
        "text": text,
        "spans": [{**span, "text": text[span["start"]:span["end"]]} for span in sorted(spans, key=lambda s: s["start"])],
        "updated_at": record.get("updated_at") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def load_annotations(path: Optional[Path] = None) -> dict[str, dict[str, Any]]:
    path = path or annotated_dir() / ANNOTATIONS_FILE
    records: dict[str, dict[str, Any]] = {}
    if not path.exists():
        return records
    with path.open("r", encoding="utf-8-sig") as handle:
        for number, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path.name} line {number} is not valid JSON: {exc}") from exc
            records[str(record["id"])] = record
    return records


def _write_atomic(path: Path, content: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def write_annotations(records: dict[str, dict[str, Any]], directory: Optional[Path] = None) -> dict[str, str]:
    directory = directory or annotated_dir()
    directory.mkdir(parents=True, exist_ok=True)
    jsonl, bio, conll = [], [], []
    for record in records.values():
        jsonl.append(json.dumps(record, ensure_ascii=False))
        tokens, tags = spans_to_bio(record["text"], record["spans"])
        bio.append(json.dumps({"id": record["id"], "tokens": tokens, "tags": tags}, ensure_ascii=False))
        conll.append(f"# id = {record['id']}\n" + "\n".join(f"{t}\t{g}" for t, g in zip(tokens, tags)))
    paths = {
        "annotations": directory / ANNOTATIONS_FILE,
        "bio": directory / BIO_FILE,
        "conll": directory / CONLL_FILE,
    }
    _write_atomic(paths["annotations"], "\n".join(jsonl) + ("\n" if jsonl else ""))
    _write_atomic(paths["bio"], "\n".join(bio) + ("\n" if bio else ""))
    _write_atomic(paths["conll"], "\n\n".join(conll) + ("\n" if conll else ""))
    return {key: str(path) for key, path in paths.items()}


def label_counts(records: Iterable[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(span["label"] for record in records for span in record.get("spans") or [])
    return {label: counts.get(label, 0) for label in ENTITY_LABELS}


@lru_cache(maxsize=2)
def _read_sentences(path_str: str, mtime_ns: int) -> tuple[dict[str, Any], ...]:
    sentences = []
    with Path(path_str).open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            doc = json.loads(line)
            doc_id = str(doc.get("id") or len(sentences))
            for index, sentence in enumerate(split_sentences(str(doc.get("text") or ""))):
                if sum(1 for token, _, _ in tokenize_with_spans(sentence) if is_word_token(token)) < 3:
                    continue
                sentences.append({
                    "id": f"{doc_id}:{index}",
                    "doc_id": doc_id,
                    "source": doc.get("source"),
                    "category": doc.get("category"),
                    "text": sentence,
                })
    return tuple(sentences)


def corpus_sentences(path: Optional[Path] = None) -> tuple[dict[str, Any], ...]:
    path = path or docs_path()
    if not path.exists():
        raise FileNotFoundError(str(path))
    return _read_sentences(str(path), path.stat().st_mtime_ns)


def load_bio_dataset(path: Optional[Path] = None) -> list[dict[str, Any]]:
    """Annotations as [{"id","tokens","tags"}] built from the span records."""
    return [
        {"id": record["id"], **dict(zip(("tokens", "tags"), spans_to_bio(record["text"], record["spans"])))}
        for record in load_annotations(path).values()
    ]
