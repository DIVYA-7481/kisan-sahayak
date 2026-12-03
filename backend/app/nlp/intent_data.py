"""Seed dataset and text preparation shared by intent training and prediction.

The dataset is a tab-separated file (``intent<TAB>style<TAB>query``) so it can be edited by hand.
``prepare`` and ``word_tokens`` are module-level functions on purpose: scikit-learn pickles a
vectoriser together with a reference to them, and pickle can only refer to importable functions.
"""
from __future__ import annotations

import random
from collections import Counter
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.nlp.hindi_text import normalize, tokenize

INTENTS = ("disease", "price", "scheme", "weather", "general")
STYLES = ("dev", "hin", "mix")
SEED_FILE = "intent_seed.tsv"


def seed_path() -> Path:
    return get_settings().data_dir / "intents" / SEED_FILE


def prepare(text: str) -> str:
    # casefold so romanised Hindi ("Mandi", "MANDI") shares features; Devanagari is unaffected.
    return normalize(text).casefold()


def word_tokens(text: str) -> list[str]:
    # scikit-learn's default token pattern treats Devanagari vowel signs as non-word characters and
    # splits "पत्तियाँ" into pieces, so words come from the project tokenizer instead.
    return [token for token in tokenize(prepare(text), normalize_first=False) if any(ch.isalnum() for ch in token)]


def load_seed(path: Path | None = None) -> list[dict[str, Any]]:
    path = path or seed_path()
    if not path.exists():
        raise FileNotFoundError(f"Intent seed dataset not found at {path}")
    rows, seen = [], set()
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.rstrip("\n").split("\t")
        if len(parts) != 3:
            raise ValueError(f"{path.name}:{number}: expected intent<TAB>style<TAB>query")
        intent, style, text = (part.strip() for part in parts)
        if intent not in INTENTS or style not in STYLES or not text:
            raise ValueError(f"{path.name}:{number}: bad intent/style/text {parts!r}")
        key = prepare(text)
        if key in seen:
            raise ValueError(f"{path.name}:{number}: duplicate query {text!r}")
        seen.add(key)
        rows.append({"id": f"intent-{len(rows):03d}", "text": text, "intent": intent, "style": style})
    return rows


def stratified_split(rows: list[dict[str, Any]], test_frac: float, seed: int) -> tuple[list, list]:
    """Shuffle within each intent so train and test keep the same class balance."""
    rng = random.Random(seed)
    train: list[dict[str, Any]] = []
    test: list[dict[str, Any]] = []
    for intent in INTENTS:
        group = [row for row in rows if row["intent"] == intent]
        rng.shuffle(group)
        n_test = max(1, round(len(group) * test_frac)) if len(group) > 1 else 0
        test.extend(group[:n_test])
        train.extend(group[n_test:])
    return train, test


def dataset_info(rows: list[dict[str, Any]], train: list, test: list) -> dict[str, Any]:
    return {
        "num_examples": len(rows),
        "train_examples": len(train),
        "test_examples": len(test),
        "label_counts": dict(Counter(row["intent"] for row in rows)),
        "style_counts": dict(Counter(row["style"] for row in rows)),
        "test_label_counts": dict(Counter(row["intent"] for row in test)),
    }
