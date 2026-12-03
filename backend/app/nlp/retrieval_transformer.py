"""Pretrained transformers used by retrieval: a bi-encoder for embedding search and a cross-encoder reranker.

Neither is fine-tuned here; both are loaded from the HuggingFace cache by model id.
"""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import torch
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer

DEFAULT_ENCODER = "intfloat/multilingual-e5-small"
DEFAULT_RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"


class SentenceEncoder:
    """Bi-encoder: query and passage are embedded independently, so passage vectors can be precomputed."""

    def __init__(self, name: str = DEFAULT_ENCODER, max_length: int = 256, batch_size: int = 16) -> None:
        self.name = name
        self.max_length = max_length
        self.batch_size = batch_size
        self.tokenizer = AutoTokenizer.from_pretrained(name)
        self.model = AutoModel.from_pretrained(name).eval()

    @torch.no_grad()
    def _encode(self, texts: Sequence[str], prefix: str) -> np.ndarray:
        batches = []
        for start in range(0, len(texts), self.batch_size):
            chunk = [prefix + text for text in texts[start:start + self.batch_size]]
            encoding = self.tokenizer(chunk, padding=True, truncation=True, max_length=self.max_length,
                                      return_tensors="pt")
            hidden = self.model(**encoding).last_hidden_state
            mask = encoding["attention_mask"].unsqueeze(-1).to(hidden.dtype)
            pooled = (hidden * mask).sum(1) / mask.sum(1)
            batches.append(torch.nn.functional.normalize(pooled, dim=-1).cpu().numpy())
        return np.concatenate(batches).astype("float32")

    # E5 models were trained with these prefixes; without them retrieval quality drops noticeably.
    def encode_queries(self, texts: Sequence[str]) -> np.ndarray:
        return self._encode(texts, "query: ")

    def encode_passages(self, texts: Sequence[str]) -> np.ndarray:
        return self._encode(texts, "passage: ")


class CrossEncoder:
    """Scores (query, passage) pairs jointly, which is more accurate than comparing two vectors but
    needs one forward pass per candidate, so it only runs on a short list."""

    def __init__(self, name: str = DEFAULT_RERANKER, max_length: int = 256, batch_size: int = 16) -> None:
        self.name = name
        self.max_length = max_length
        self.batch_size = batch_size
        self.tokenizer = AutoTokenizer.from_pretrained(name)
        self.model: Any = AutoModelForSequenceClassification.from_pretrained(name).eval()

    @torch.no_grad()
    def score(self, query: str, passages: Sequence[str]) -> list[float]:
        scores: list[float] = []
        for start in range(0, len(passages), self.batch_size):
            chunk = list(passages[start:start + self.batch_size])
            encoding = self.tokenizer([query] * len(chunk), chunk, padding=True, truncation="only_second",
                                      max_length=self.max_length, return_tensors="pt")
            logits = self.model(**encoding).logits
            scores.extend(logits[:, -1].float().tolist())
        return scores
