"""Gazetteer and dosage-rule matching over Hindi tokens.

``data/gazetteer/agri_gazetteer.tsv`` lists ``term<TAB>label`` pairs. Matching is
longest-first over casefolded tokens, so "पीला रतुआ" (DISEASE) wins over "रतुआ".
DOSAGE spans come from a rule (number + unit, optional "प्रति" + unit) because a
gazetteer cannot enumerate numbers. Used for CRF features, annotation
suggestions and silver labels.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Sequence

from app.config import get_settings
from app.nlp.hindi_text import normalize, tokenize
from app.nlp.lexicons import UNIT_TERMS

GAZETTEER_FILE = "agri_gazetteer.tsv"
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_EXTRA_UNITS = frozenset(normalize(word).casefold() for word in "किग्रा मिली ग्राम लीटर बोरी बैग पैकेट".split())
UNITS = frozenset(unit.casefold() for unit in UNIT_TERMS) | _EXTRA_UNITS

Span = tuple[int, int, str]  # token start, token end (exclusive), label


def gazetteer_path() -> Path:
    return get_settings().data_dir / "gazetteer" / GAZETTEER_FILE


@lru_cache(maxsize=4)
def _parse(path_str: str, mtime_ns: int) -> tuple[dict[tuple[str, ...], str], int]:
    phrases: dict[tuple[str, ...], str] = {}
    for raw in Path(path_str).read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        term, _, label = line.partition("\t")
        key = tuple(token.casefold() for token in tokenize(term))
        if key and label.strip():
            phrases.setdefault(key, label.strip())
    return phrases, max((len(key) for key in phrases), default=1)


def load_gazetteer() -> tuple[dict[tuple[str, ...], str], int]:
    path = gazetteer_path()
    if not path.exists():
        return {}, 1
    return _parse(str(path), path.stat().st_mtime_ns)


def is_number(token: str) -> bool:
    return bool(_NUMBER.fullmatch(token))


def is_unit(token: str) -> bool:
    return token.casefold() in UNITS


def dosage_spans(tokens: Sequence[str]) -> list[Span]:
    """Number (or range "2-3" / "2 से 3") followed by a unit, optionally "प्रति <unit>"."""
    spans: list[Span] = []
    i = 0
    while i < len(tokens):
        if not is_number(tokens[i]):
            i += 1
            continue
        j = i + 1
        if j + 1 < len(tokens) and tokens[j] in ("-", "से") and is_number(tokens[j + 1]):
            j += 2
        if j < len(tokens) and is_unit(tokens[j]):
            j += 1
            if j + 1 < len(tokens) and tokens[j] == "प्रति" and is_unit(tokens[j + 1]):
                j += 2
            spans.append((i, j, "DOSAGE"))
            i = j
        else:
            i += 1
    return spans


def gazetteer_spans(tokens: Sequence[str]) -> list[Span]:
    phrases, max_len = load_gazetteer()
    lowered = [token.casefold() for token in tokens]
    spans: list[Span] = []
    i = 0
    while i < len(tokens):
        matched = 0
        for n in range(min(max_len, len(tokens) - i), 0, -1):
            label = phrases.get(tuple(lowered[i:i + n]))
            if label:
                spans.append((i, i + n, label))
                matched = n
                break
        i += matched or 1
    return spans


def suggest_spans(tokens: Sequence[str]) -> list[Span]:
    """Dosage rule first, then non-overlapping gazetteer matches."""
    spans = dosage_spans(tokens)
    taken = {k for start, end, _ in spans for k in range(start, end)}
    for start, end, label in gazetteer_spans(tokens):
        if not any(k in taken for k in range(start, end)):
            spans.append((start, end, label))
    return sorted(spans)


def spans_to_tags(num_tokens: int, spans: Sequence[Span]) -> list[str]:
    tags = ["O"] * num_tokens
    for start, end, label in spans:
        tags[start] = f"B-{label}"
        for k in range(start + 1, end):
            tags[k] = f"I-{label}"
    return tags
