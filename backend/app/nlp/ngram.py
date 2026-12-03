"""N-gram language models written from scratch.

The unigram model uses add-k smoothing. Orders 2-4 default to interpolated
Kneser-Ney: every level discounts its observed counts by ``D`` and gives the
freed mass to the next-lower level, and every level below the top uses
*continuation counts* (how many distinct words precede an n-gram) instead of
raw counts. The lowest level is interpolated with a uniform distribution, so
every vocabulary item, including ``<unk>``, gets a non-zero probability and
each conditional distribution sums to 1.

Training and inference share ``lm_tokens`` and the vocabulary mapping, so the
n-gram and neural models are scored on exactly the same token stream.
"""
from __future__ import annotations

import math
import pickle
import re
from collections import Counter
from pathlib import Path
from typing import Iterable, Sequence

from app.nlp.hindi_text import is_word_token, tokenize

BOS, EOS, UNK, NUM = "<s>", "</s>", "<unk>", "<num>"
_NUMERIC = re.compile(r"\d+(?:[.,]\d+)*")


def lm_token_pairs(sentence: str) -> list[tuple[str, str]]:
    """(surface, lm_token) pairs for one sentence; punctuation is dropped."""
    pairs = []
    for token in tokenize(sentence):
        if not is_word_token(token):
            continue
        # Dosages (2.5, 200, 6,000) would each become a rare type; one <num> class keeps them learnable.
        pairs.append((token, NUM if _NUMERIC.fullmatch(token) else token.casefold()))
    return pairs


def lm_tokens(sentence: str) -> list[str]:
    return [lm for _, lm in lm_token_pairs(sentence)]


def build_vocab(sentences: Iterable[Sequence[str]], min_count: int = 2) -> list[str]:
    """Training words seen at least ``min_count`` times, plus <unk> and </s>.

    Words below the threshold are mapped to <unk> in training, which is what
    teaches every model how likely an unseen word is.
    """
    counts = Counter(token for sentence in sentences for token in sentence)
    words = sorted(word for word, count in counts.items() if count >= min_count and word not in (UNK, EOS, BOS))
    return [UNK, EOS] + words


def map_to_vocab(tokens: Sequence[str], vocab: set[str]) -> list[str]:
    return [token if token in vocab else UNK for token in tokens]


class NGramLM:
    def __init__(
        self,
        order: int,
        vocab: Sequence[str],
        smoothing: str = "kn",
        discount: float = 0.75,
        k: float = 0.1,
    ) -> None:
        if order < 1:
            raise ValueError("order must be at least 1")
        if smoothing not in ("kn", "addk"):
            raise ValueError("smoothing must be 'kn' or 'addk'")
        if not 0 < discount < 1:
            raise ValueError("discount must be between 0 and 1")
        if k <= 0:
            raise ValueError("k must be positive")
        self.order = order
        self.vocab = list(vocab)
        self.vocab_set = set(self.vocab)
        # Kneser-Ney needs a lower order to back off to, so a unigram is always add-k.
        self.smoothing = "addk" if order == 1 else smoothing
        self.discount = discount
        self.k = k
        self.counts: dict[int, Counter] = {}
        self.context_total: dict[int, Counter] = {}
        self.context_types: dict[int, Counter] = {}

    @property
    def name(self) -> str:
        return {1: "unigram", 2: "bigram", 3: "trigram", 4: "fourgram"}.get(self.order, f"{self.order}gram")

    @property
    def smoothing_label(self) -> str:
        if self.smoothing == "addk":
            return f"add-k (k={self.k:g})"
        return f"interpolated Kneser-Ney (D={self.discount:g})"

    @property
    def num_ngrams(self) -> int:
        return sum(len(counter) for counter in self.counts.values())

    def _pad(self, sentence: Sequence[str]) -> list[str]:
        return [BOS] * (self.order - 1) + map_to_vocab(sentence, self.vocab_set) + [EOS]

    def fit(self, sentences: Iterable[Sequence[str]]) -> "NGramLM":
        n = self.order
        highest: Counter = Counter()
        for sentence in sentences:
            padded = self._pad(sentence)
            for i in range(n - 1, len(padded)):
                highest[tuple(padded[i - n + 1:i + 1])] += 1

        self.counts = {n: highest}
        for level in range(n - 1, 0, -1):
            lower: Counter = Counter()
            if self.smoothing == "kn":
                # Continuation count: number of distinct left contexts of each shorter n-gram.
                for gram in self.counts[level + 1]:
                    lower[gram[1:]] += 1
            else:
                for gram, count in self.counts[level + 1].items():
                    lower[gram[1:]] += count
            self.counts[level] = lower

        for level, counter in self.counts.items():
            totals: Counter = Counter()
            types: Counter = Counter()
            for gram, count in counter.items():
                totals[gram[:-1]] += count
                types[gram[:-1]] += 1
            self.context_total[level] = totals
            self.context_types[level] = types
        return self

    def _context(self, history: Sequence[str]) -> tuple[str, ...]:
        if self.order == 1:
            return ()
        mapped = [token if token in self.vocab_set or token == BOS else UNK for token in history]
        padded = [BOS] * (self.order - 1) + mapped
        return tuple(padded[-(self.order - 1):])

    def _addk(self, word: str, context: tuple[str, ...]) -> float:
        level = self.order
        count = self.counts[level].get(context + (word,), 0)
        total = self.context_total[level].get(context, 0)
        return (count + self.k) / (total + self.k * len(self.vocab))

    def _kn(self, word: str, context: tuple[str, ...], level: int) -> float:
        d = self.discount
        if level == 1:
            total = self.context_total[1].get((), 0)
            if total == 0:
                return 1.0 / len(self.vocab)
            count = self.counts[1].get((word,), 0)
            types = self.context_types[1].get((), 0)
            return max(count - d, 0.0) / total + d * types / total / len(self.vocab)

        history = context[len(context) - (level - 1):]
        lower = self._kn(word, context, level - 1)
        total = self.context_total[level].get(history, 0)
        if total == 0:
            return lower
        count = self.counts[level].get(history + (word,), 0)
        types = self.context_types[level][history]
        return max(count - d, 0.0) / total + d * types / total * lower

    def prob(self, word: str, history: Sequence[str]) -> float:
        word = word if word in self.vocab_set else UNK
        context = self._context(history)
        if self.smoothing == "addk":
            return self._addk(word, context)
        return self._kn(word, context, self.order)

    def score(self, tokens: Sequence[str]) -> list[float]:
        """Natural-log probability of each token and of the closing </s>."""
        history: list[str] = []
        log_probs = []
        for token in list(tokens) + [EOS]:
            log_probs.append(math.log(self.prob(token, history)))
            history.append(token)
        return log_probs

    def next_distribution(self, history: Sequence[str]) -> list[tuple[str, float]]:
        context = self._context(history)
        if self.smoothing == "addk":
            items = [(word, self._addk(word, context)) for word in self.vocab]
        else:
            items = [(word, self._kn(word, context, self.order)) for word in self.vocab]
        return sorted(items, key=lambda pair: -pair[1])

    def perplexity(self, sentences: Iterable[Sequence[str]]) -> float:
        total, count = 0.0, 0
        for sentence in sentences:
            scores = self.score(sentence)
            total += sum(scores)
            count += len(scores)
        if count == 0:
            raise ValueError("No tokens to evaluate.")
        return math.exp(-total / count)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as handle:
            pickle.dump(self, handle, protocol=pickle.HIGHEST_PROTOCOL)

    @staticmethod
    def load(path: Path) -> "NGramLM":
        with path.open("rb") as handle:
            model = pickle.load(handle)
        if not isinstance(model, NGramLM):
            raise ValueError(f"{path} does not contain an NGramLM")
        return model
