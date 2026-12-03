"""Transformer token classification (MuRIL / IndicBERT) for Hindi NER.

WordPiece/SentencePiece split one Hindi word into several subwords. For
training, only the first subword of each word carries the word's BIO label;
the other subwords get -100 so the loss ignores them. At prediction time the
first subword's distribution is the word's prediction. This needs a *fast*
tokenizer, because ``word_ids()`` is what maps subwords back to words.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, Sequence

import torch
from transformers import AutoModelForTokenClassification, AutoTokenizer

from app.nlp.ner_data import ENTITY_LABELS, repair_bio

TAGS = ["O"] + [f"{prefix}-{label}" for label in ENTITY_LABELS for prefix in ("B", "I")]
MODEL_INPUTS = ("input_ids", "attention_mask", "token_type_ids")


def load_tokenizer(name_or_path: str) -> Any:
    tokenizer = AutoTokenizer.from_pretrained(name_or_path, use_fast=True)
    if not tokenizer.is_fast:
        raise ValueError(f"{name_or_path} has no fast tokenizer, so subword-to-word alignment is unavailable.")
    return tokenizer


def encode_words(tokenizer: Any, words: Sequence[str], tags: Optional[Sequence[str]] = None,
                 max_length: int = 128) -> dict[str, list[int]]:
    encoding = tokenizer(list(words), is_split_into_words=True, truncation=True, max_length=max_length)
    item = {key: encoding[key] for key in MODEL_INPUTS if key in encoding}
    if tags is not None:
        label2id = {tag: i for i, tag in enumerate(TAGS)}
        labels, previous = [], None
        for word_id in encoding.word_ids():
            if word_id is None or word_id == previous:
                labels.append(-100)
            else:
                labels.append(label2id[tags[word_id]])
            previous = word_id
        item["labels"] = labels
    return item


class TransformerTagger:
    def __init__(self, tokenizer: Any, model: Any, base_model: Optional[str] = None) -> None:
        self.tokenizer = tokenizer
        self.model = model
        self.model.eval()
        self.id2label = {int(k): v for k, v in model.config.id2label.items()}
        self.base_model = base_model or getattr(model.config, "_name_or_path", None)

    @staticmethod
    def load(directory: Path) -> "TransformerTagger":
        tokenizer = load_tokenizer(str(directory))
        model = AutoModelForTokenClassification.from_pretrained(str(directory))
        return TransformerTagger(tokenizer, model, getattr(model.config, "base_model_name", None))

    @torch.no_grad()
    def predict(self, words: Sequence[str]) -> tuple[list[str], list[float]]:
        if not words:
            return [], []
        encoding = self.tokenizer(list(words), is_split_into_words=True, truncation=True,
                                  max_length=512, return_tensors="pt")
        inputs = {key: encoding[key] for key in MODEL_INPUTS if key in encoding}
        probs = torch.softmax(self.model(**inputs).logits[0], dim=-1)
        tags = ["O"] * len(words)
        scores = [1.0] * len(words)
        seen: set[int] = set()
        for position, word_id in enumerate(encoding.word_ids()):
            if word_id is None or word_id in seen:
                continue
            seen.add(word_id)
            prob, index = probs[position].max(dim=-1)
            tags[word_id] = self.id2label[int(index)]
            scores[word_id] = float(prob)
        return repair_bio(tags), scores
