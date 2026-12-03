"""Word-level LSTM language model (PyTorch) and its inference wrapper.

Index layout: 0 = <pad>, 1 = <s> (inputs only), then the shared LM vocabulary
(<unk>, </s>, words). The two input-only symbols are masked out of the softmax,
so the model predicts over exactly the same vocabulary as the n-gram models and
the perplexities are comparable.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Sequence

import torch
from torch import nn

from app.nlp.ngram import BOS, EOS, UNK

PAD = "<pad>"
NUM_INPUT_ONLY = 2


class LSTMLanguageModel(nn.Module):
    def __init__(self, vocab_size: int, emb_dim: int = 64, hidden_dim: int = 128,
                 num_layers: int = 1, dropout: float = 0.3) -> None:
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, emb_dim, padding_idx=0)
        self.lstm = nn.LSTM(emb_dim, hidden_dim, num_layers=num_layers, batch_first=True,
                            dropout=dropout if num_layers > 1 else 0.0)
        self.dropout = nn.Dropout(dropout)
        self.out = nn.Linear(hidden_dim, vocab_size)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        hidden, _ = self.lstm(self.dropout(self.embedding(inputs)))
        logits = self.out(self.dropout(hidden))
        mask = torch.zeros(logits.size(-1), dtype=torch.bool, device=logits.device)
        mask[:NUM_INPUT_ONLY] = True
        return logits.masked_fill(mask, float("-inf"))


def build_itos(vocab: Sequence[str]) -> list[str]:
    return [PAD, BOS] + list(vocab)


class NeuralLM:
    """Inference wrapper with the same interface as ``NGramLM``."""

    name = "lstm"

    def __init__(self, checkpoint: dict[str, Any]) -> None:
        self.config = checkpoint["config"]
        self.itos: list[str] = checkpoint["itos"]
        self.stoi = {token: index for index, token in enumerate(self.itos)}
        self.vocab = self.itos[NUM_INPUT_ONLY:]
        self.vocab_set = set(self.vocab)
        self.model = LSTMLanguageModel(
            len(self.itos),
            emb_dim=self.config["emb_dim"],
            hidden_dim=self.config["hidden_dim"],
            num_layers=self.config["num_layers"],
            dropout=self.config["dropout"],
        )
        self.model.load_state_dict(checkpoint["state_dict"])
        self.model.eval()

    @staticmethod
    def load(path: Path) -> "NeuralLM":
        return NeuralLM(torch.load(path, map_location="cpu", weights_only=False))

    def _ids(self, tokens: Sequence[str]) -> list[int]:
        unk = self.stoi[UNK]
        return [self.stoi.get(token, unk) for token in tokens]

    @torch.no_grad()
    def score(self, tokens: Sequence[str]) -> list[float]:
        inputs = torch.tensor([[self.stoi[BOS]] + self._ids(tokens)])
        targets = self._ids(list(tokens) + [EOS])
        log_probs = torch.log_softmax(self.model(inputs)[0], dim=-1)
        return [float(log_probs[i, target]) for i, target in enumerate(targets)]

    @torch.no_grad()
    def next_distribution(self, history: Sequence[str]) -> list[tuple[str, float]]:
        inputs = torch.tensor([[self.stoi[BOS]] + self._ids(history)])
        probs = torch.softmax(self.model(inputs)[0, -1], dim=-1)
        items = [(self.itos[i], float(probs[i])) for i in range(NUM_INPUT_ONLY, len(self.itos))]
        return sorted(items, key=lambda pair: -pair[1])

    def perplexity(self, sentences: Sequence[Sequence[str]]) -> float:
        total, count = 0.0, 0
        for sentence in sentences:
            scores = self.score(sentence)
            total += sum(scores)
            count += len(scores)
        return math.exp(-total / count)
