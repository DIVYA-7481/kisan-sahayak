"""Extractive summarisation with TextRank (Mihalcea & Tarau, 2004).

Sentences are graph nodes, edge weights are sentence similarity, and PageRank scores centrality: a
sentence that resembles many other sentences is likely to carry the main content. Two similarity
backends share the same graph code:

* ``extractive`` - word TF-IDF + character n-gram TF-IDF (no model download).
* ``embedding``  - cosine of multilingual sentence-encoder vectors (the retrieval encoder).

With a ``query`` the random-surfer teleport vector is biased toward sentences similar to it (topic-
sensitive PageRank), which is how the chatbot keeps an advisory summary on the farmer's problem.
"""
from __future__ import annotations

from typing import Optional, Sequence

import numpy as np
from fastapi import HTTPException

from app.nlp.hindi_text import content_tokens, normalize, split_sentences
from app.schemas.summarize import SentenceScore, SummarizeRequest, SummarizeResponse

DAMPING = 0.85
MAX_ITERATIONS = 100
TOLERANCE = 1e-8
# Keeps every teleport probability positive so a query with no overlap degrades to plain TextRank.
QUERY_FLOOR = 1e-3

Similarity = tuple[np.ndarray, Optional[np.ndarray]]


def _http_error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def _tfidf_similarity(sentences: Sequence[str], query: Optional[str]) -> Similarity:
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _http_error(503, "SUMMARIZE_DEPENDENCY_MISSING", "scikit-learn is not installed.") from exc

    # Same two feature sets as the retrievers: words carry the topic, character n-grams absorb Hindi
    # inflection so "पत्ती" and "पत्तियों" still overlap.
    word = TfidfVectorizer(tokenizer=content_tokens, token_pattern=None, lowercase=False, sublinear_tf=True)
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), lowercase=False, sublinear_tf=True)
    texts = list(sentences)
    try:
        w = word.fit_transform(texts)
    except ValueError:  # every sentence was stopwords only, so there is no vocabulary to compare
        return np.zeros((len(texts), len(texts))), None
    c = char.fit_transform(texts)
    sim = ((w @ w.T).toarray() + (c @ c.T).toarray()) / 2
    if query is None:
        return sim, None
    q = (w @ word.transform([query]).T).toarray().ravel() + (c @ char.transform([query]).T).toarray().ravel()
    return sim, q / 2


def _embedding_similarity(sentences: Sequence[str], query: Optional[str]) -> Similarity:
    from app.nlp.retrieval import get_retriever

    encoder = get_retriever("embedding").encoder  # raises a 503 when the index was never built
    vectors = np.asarray(encoder.encode_passages(list(sentences)), dtype=np.float64)
    sim = vectors @ vectors.T
    n = len(sentences)
    # Encoder cosines sit in a narrow high band (about 0.75-0.95), which would make every edge about
    # equal and the PageRank flat. Subtracting the mean off-diagonal cosine keeps only above-average links.
    if n > 1:
        off_diagonal = (sim.sum() - np.trace(sim)) / (n * (n - 1))
        sim = np.clip(sim - off_diagonal, 0.0, None)
    if query is None:
        return sim, None
    q = vectors @ np.asarray(encoder.encode_queries([query]), dtype=np.float64).ravel()
    return sim, np.clip(q - q.mean(), 0.0, None)


def _pagerank(similarity: np.ndarray, bias: Optional[np.ndarray]) -> np.ndarray:
    n = similarity.shape[0]
    weights = similarity.copy()
    np.fill_diagonal(weights, 0.0)  # a sentence must not vote for itself
    out = weights.sum(axis=1, keepdims=True)
    # A sentence similar to nothing is a dangling node; letting it jump anywhere keeps the matrix stochastic.
    transition = np.where(out > 0, weights / np.maximum(out, 1e-12), 1.0 / n)
    if bias is None:
        teleport = np.full(n, 1.0 / n)
    else:
        teleport = bias + QUERY_FLOOR
        teleport = teleport / teleport.sum()
    rank = np.full(n, 1.0 / n)
    for _ in range(MAX_ITERATIONS):
        updated = (1 - DAMPING) * teleport + DAMPING * transition.T @ rank
        done = np.abs(updated - rank).sum() < TOLERANCE
        rank = updated
        if done:
            break
    return rank


def score_sentences(sentences: Sequence[str], method: str = "extractive", query: Optional[str] = None) -> list[float]:
    """Centrality score per sentence, scaled so the best one is 1.0."""
    if len(sentences) == 1:
        return [1.0]
    backend = _embedding_similarity if method == "embedding" else _tfidf_similarity
    similarity, bias = backend(sentences, normalize(query) if query else None)
    rank = _pagerank(similarity, bias)
    return (rank / rank.max()).tolist()


def pick(scores: Sequence[float], k: int) -> list[int]:
    """Indices of the k best sentences, back in reading order (a summary should read like the source)."""
    best = sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:k]
    return sorted(best)


def summarize(req: SummarizeRequest) -> SummarizeResponse:
    text = normalize(req.text)
    sentences = split_sentences(text)
    if not sentences:
        raise ValueError("Text has no sentences after normalization.")

    scores = score_sentences(sentences, req.method)
    chosen = pick(scores, req.max_sentences)
    summary = " ".join(sentences[i] for i in chosen)
    original_words, summary_words = len(text.split()), len(summary.split())
    note = ("The text already has no more sentences than max_sentences, so nothing was dropped."
            if len(sentences) <= req.max_sentences else None)
    return SummarizeResponse(
        summary=summary, method=req.method,
        sentences=[SentenceScore(index=i, text=s, score=round(scores[i], 4), selected=i in chosen)
                   for i, s in enumerate(sentences)],
        num_sentences_in=len(sentences), num_sentences_out=len(chosen),
        original_chars=len(text), summary_chars=len(summary),
        original_words=original_words, summary_words=summary_words,
        compression_ratio=round(summary_words / max(original_words, 1), 3),
        note=note, mock=False,
    )
