"""CRF features for Hindi agricultural NER.

Devanagari vowel signs (matras) and nasal marks are separate code points, so
short character suffixes capture inflection directly: "ों" marks the oblique
plural (पत्तियों), "ियां" the direct plural (धारियां). Prefixes catch shared
stems of chemical names, and the gazetteer/dosage tags give the CRF a strong
but overridable prior. Each token also sees the features of its ±2 neighbours.
"""
from __future__ import annotations

from typing import Sequence

from app.nlp.gazetteer import is_number, is_unit, spans_to_tags, suggest_spans
from app.nlp.hindi_text import HINDI_STOPWORDS
from app.nlp.lexicons import CHEMICAL_SUFFIXES


def _shape(token: str) -> str:
    if is_number(token):
        return "num"
    classes = set()
    for ch in token:
        if "\u0900" <= ch <= "\u097f":
            classes.add("deva")
        elif ch.isascii() and ch.isalpha():
            classes.add("upper" if ch.isupper() else "latin")
        elif ch.isdigit():
            classes.add("digit")
        else:
            classes.add("punct")
    return "+".join(sorted(classes)) or "empty"


def _token_features(token: str, gaz_tag: str) -> dict[str, object]:
    lower = token.casefold()
    features: dict[str, object] = {
        "w": lower,
        "shape": _shape(token),
        "len": min(len(token), 8),
        "num": is_number(token),
        "unit": is_unit(token),
        "stop": lower in HINDI_STOPWORDS,
        "chem_suffix": any(lower.endswith(suffix) for suffix in CHEMICAL_SUFFIXES),
        "hyphen": "-" in token,
        "gaz": gaz_tag,
        "gaz_type": gaz_tag[2:] if gaz_tag != "O" else "O",
    }
    for k in (1, 2, 3):
        features[f"pre{k}"] = lower[:k]
    for k in (1, 2, 3, 4):
        features[f"suf{k}"] = lower[-k:]
    return features


_CONTEXT_KEYS = ("w", "suf2", "shape", "num", "unit", "gaz", "stop")


def sentence_features(tokens: Sequence[str]) -> list[dict[str, object]]:
    gaz_tags = spans_to_tags(len(tokens), suggest_spans(tokens))
    base = [_token_features(token, tag) for token, tag in zip(tokens, gaz_tags)]
    result = []
    for i, own in enumerate(base):
        features: dict[str, object] = {"bias": 1.0, **own}
        for offset in (-2, -1, 1, 2):
            j = i + offset
            if 0 <= j < len(base):
                for key in _CONTEXT_KEYS:
                    features[f"{offset:+d}:{key}"] = base[j][key]
            elif offset == -1:
                features["BOS"] = True
            elif offset == 1:
                features["EOS"] = True
        result.append(features)
    return result
