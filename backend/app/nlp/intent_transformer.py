"""Sequence-classification head on MuRIL / IndicBERT for the five intents.

The whole query is one sequence, so unlike NER there is no subword-to-word alignment:
the [CLS] representation feeds a linear layer over the five intents.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from app.nlp.intent_data import prepare

MODEL_INPUTS = ("input_ids", "attention_mask", "token_type_ids")


def encode(tokenizer: Any, text: str, max_length: int = 64) -> dict[str, list[int]]:
    # prepare() casefolds Latin text. google/muril-base-cased is a cased vocabulary, so this trades a
    # little capitalisation signal for the same input normalisation the TF-IDF model sees.
    encoding = tokenizer(prepare(text), truncation=True, max_length=max_length)
    return {key: encoding[key] for key in MODEL_INPUTS if key in encoding}


class IntentTransformer:
    def __init__(self, tokenizer: Any, model: Any, base_model: Optional[str] = None) -> None:
        self.tokenizer = tokenizer
        self.model = model
        self.model.eval()
        self.id2label = {int(k): v for k, v in model.config.id2label.items()}
        self.base_model = base_model or getattr(model.config, "_name_or_path", None)

    @staticmethod
    def load(directory: Path) -> "IntentTransformer":
        tokenizer = AutoTokenizer.from_pretrained(str(directory))
        model = AutoModelForSequenceClassification.from_pretrained(str(directory))
        return IntentTransformer(tokenizer, model, getattr(model.config, "base_model_name", None))

    @torch.no_grad()
    def predict_proba(self, text: str) -> dict[str, float]:
        encoding = self.tokenizer(prepare(text), truncation=True, max_length=512, return_tensors="pt")
        inputs = {key: encoding[key] for key in MODEL_INPUTS if key in encoding}
        probs = torch.softmax(self.model(**inputs).logits[0], dim=-1).tolist()
        return {self.id2label[i]: float(p) for i, p in enumerate(probs)}
