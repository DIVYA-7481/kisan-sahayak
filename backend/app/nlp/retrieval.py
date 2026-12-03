"""Runtime retrieval QA: three retrievers behind one interface.

* ``tfidf``: word and character n-gram TF-IDF (lexical).
* ``embedding``: multilingual sentence encoder + exact FAISS inner-product search (dense).
* ``transformer``: the embedding top-N reordered by a cross-encoder.

Artifacts come from ``python -m scripts.retrieval``: the knowledge base ``data/cleaned/kb.jsonl`` and
``models/retrieval/{faiss.index, meta.json, retrieval_metrics.json}``. Everything is loaded lazily and
cached by file mtime, so rebuilding needs no API restart. The TF-IDF index is refitted from the KB at
load time (milliseconds at this size), so it can never be out of step with the KB.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from abc import ABC, abstractmethod
from functools import lru_cache
from os.path import commonprefix
from pathlib import Path
from typing import Any, Optional, Protocol, Sequence

from fastapi import HTTPException
from pydantic import ValidationError

from app.config import get_settings
from app.nlp.hindi_text import content_tokens, is_word_token, normalize, tokenize_with_spans
from app.nlp.intent_data import prepare, word_tokens
from app.nlp.retrieval_kb import kb_path, load_kb
from app.schemas.retrieval import (
    RetrievalHit,
    RetrievalMetricsRequest,
    RetrievalMetricsResponse,
    RetrievalRequest,
    RetrievalResponse,
)

METHODS = ("tfidf", "embedding", "transformer")
RERANK_DEPTH = 10
SNIPPET_CHARS = 160
METRICS_FILE = "retrieval_metrics.json"
INDEX_FILE = "faiss.index"
META_FILE = "meta.json"
SCORE_KINDS = {
    "tfidf": "cosine (mean of word and char TF-IDF)",
    "embedding": "cosine similarity",
    "transformer": "cross-encoder logit",
}

# Cached loaders are not thread-safe on their own, and FastAPI runs sync endpoints in a thread pool, so
# the frontend's three parallel requests could otherwise load the same encoder three times.
_LOCK = threading.RLock()


class Encoder(Protocol):
    name: str

    def encode_queries(self, texts: Sequence[str]) -> Any: ...
    def encode_passages(self, texts: Sequence[str]) -> Any: ...


class Reranker(Protocol):
    name: str

    def score(self, query: str, passages: Sequence[str]) -> list[float]: ...


def passage_text(entry: dict[str, Any]) -> str:
    """What every retriever indexes: the question and the answer together."""
    return f"{entry['question']} {entry['answer']}"


def _category_matches(kb: Sequence[dict[str, Any]], row: int, category: Optional[str]) -> bool:
    return category is None or kb[row]["category"] == category


class Retriever(ABC):
    method: str

    def __init__(self, kb: list[dict[str, Any]]) -> None:
        self.kb = kb

    @abstractmethod
    def search(self, query: str, top_k: int, category: Optional[str] = None) -> list[tuple[int, float]]:
        """Return ``(knowledge-base row, score)`` pairs, best first."""


class TfidfRetriever(Retriever):
    method = "tfidf"

    def __init__(self, kb: list[dict[str, Any]]) -> None:
        super().__init__(kb)
        from sklearn.feature_extraction.text import TfidfVectorizer

        # Same pair of feature sets as the intent classifier: words carry the topic, character n-grams
        # absorb Hindi inflection ("पत्ती"/"पत्तियों") and spelling variation.
        self.word = TfidfVectorizer(tokenizer=word_tokens, token_pattern=None, lowercase=False,
                                    ngram_range=(1, 2), sublinear_tf=True)
        self.char = TfidfVectorizer(analyzer="char_wb", preprocessor=prepare, lowercase=False,
                                    ngram_range=(2, 4), sublinear_tf=True)
        texts = [passage_text(entry) for entry in kb]
        self.word_matrix = self.word.fit_transform(texts)
        self.char_matrix = self.char.fit_transform(texts)

    def search(self, query: str, top_k: int, category: Optional[str] = None) -> list[tuple[int, float]]:
        # Rows are L2-normalised, so each product is a cosine; averaging keeps the score in 0-1.
        word = (self.word_matrix @ self.word.transform([query]).T).toarray().ravel()
        char = (self.char_matrix @ self.char.transform([query]).T).toarray().ravel()
        scores = (word + char) / 2
        order = sorted(range(len(scores)), key=lambda row: (-scores[row], row))
        found = [(row, float(scores[row])) for row in order
                 if scores[row] > 0 and _category_matches(self.kb, row, category)]
        return found[:top_k]


class EmbeddingRetriever(Retriever):
    method = "embedding"

    def __init__(self, kb: list[dict[str, Any]], index: Any, encoder: Encoder) -> None:
        super().__init__(kb)
        self.index = index
        self.encoder = encoder

    def search(self, query: str, top_k: int, category: Optional[str] = None) -> list[tuple[int, float]]:
        vector = self.encoder.encode_queries([query])
        # FAISS has no cheap post-filter, so with a category the whole (small) index is scanned and filtered.
        # At production size, use an IDSelector or one index per category instead.
        k = self.index.ntotal if category else min(top_k, self.index.ntotal)
        scores, rows = self.index.search(vector, k)
        found = []
        for score, row in zip(scores[0], rows[0]):
            if row >= 0 and _category_matches(self.kb, int(row), category):
                found.append((int(row), float(score)))
        return found[:top_k]


class RerankRetriever(Retriever):
    method = "transformer"

    def __init__(self, kb: list[dict[str, Any]], first_stage: Retriever, reranker: Reranker,
                 depth: int = RERANK_DEPTH) -> None:
        super().__init__(kb)
        self.first_stage = first_stage
        self.reranker = reranker
        self.depth = depth

    def search(self, query: str, top_k: int, category: Optional[str] = None) -> list[tuple[int, float]]:
        candidates = self.first_stage.search(query, self.depth, category)
        if not candidates:
            return []
        rows = [row for row, _ in candidates]
        scores = self.reranker.score(query, [passage_text(self.kb[row]) for row in rows])
        ranked = sorted(zip(rows, scores), key=lambda pair: -pair[1])
        return [(row, float(score)) for row, score in ranked[:top_k]]


def make_index(vectors: Any) -> Any:
    import faiss

    # Vectors are L2-normalised, so inner product equals cosine. IndexFlatIP is exact; approximate
    # indexes (HNSW, IVF) only pay off with far more entries than this knowledge base has.
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    return index


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- highlighting -------------------------------------------------------------------------------

def _same_word(term: str, token: str) -> bool:
    if term == token:
        return True
    shorter = min(len(term), len(token))
    # A shared stem of at least four code points covering most of the shorter word catches Hindi
    # inflection (पत्तियों/पत्तियां). Shorter words must match exactly or "धान" would match "धारा".
    common = len(commonprefix([term, token]))
    return shorter >= 4 and common >= 4 and common >= 0.75 * shorter


def query_terms(query: str) -> list[str]:
    return list(dict.fromkeys(content_tokens(query)))


def find_matches(terms: Sequence[str], text: str) -> tuple[list[tuple[int, int]], set[str]]:
    spans: list[tuple[int, int]] = []
    matched: set[str] = set()
    for token, start, end in tokenize_with_spans(text):
        if not is_word_token(token):
            continue
        folded = token.casefold()
        for term in terms:
            if _same_word(term, folded):
                spans.append((start, end))
                matched.add(term)
                break
    return spans, matched


def _snippet(text: str) -> str:
    return text if len(text) <= SNIPPET_CHARS else text[:SNIPPET_CHARS - 1].rstrip() + "…"


def _to_hit(entry: dict[str, Any], rank: int, score: float, terms: Sequence[str]) -> RetrievalHit:
    question_spans, question_matched = find_matches(terms, entry["question"])
    answer_spans, answer_matched = find_matches(terms, entry["answer"])
    matched = question_matched | answer_matched
    return RetrievalHit(
        doc_id=entry["id"], rank=rank, score=round(score, 4), title=entry["question"],
        snippet=_snippet(entry["answer"]), category=entry["category"],
        source={"name": entry["source"], "title": entry["question"], "url": entry["url"], "doc_id": entry["id"]},
        question=entry["question"], answer=entry["answer"], crop=entry["crop"], origin=entry["origin"],
        matched_terms=[term for term in terms if term in matched],
        highlights=[{"field": "question", "start": s, "end": e} for s, e in question_spans]
        + [{"field": "answer", "start": s, "end": e} for s, e in answer_spans],
    )


# --- loading ------------------------------------------------------------------------------------

def _http_error(status_code: int, code: str, message: str, **extra: Any) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message, **extra})


def _retrieval_dir() -> Path:
    return get_settings().model_dir / "retrieval"


def _not_built(what: str, path: Path) -> HTTPException:
    return _http_error(503, "RETRIEVAL_NOT_BUILT",
                       f"{what} has not been built. Run `python -m scripts.retrieval` first.", path=str(path))


def _dependency_missing(what: str) -> HTTPException:
    return _http_error(503, "RETRIEVAL_DEPENDENCY_MISSING",
                       f"{what} is not installed. Install backend/requirements-ml.txt.")


def load_encoder(name: str) -> Encoder:
    try:
        from app.nlp.retrieval_transformer import SentenceEncoder
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _dependency_missing("PyTorch/transformers") from exc
    try:
        return SentenceEncoder(name)
    except Exception as exc:
        raise _http_error(503, "RETRIEVAL_INVALID", f"Could not load the encoder {name}: {exc}") from exc


def load_reranker(name: str) -> Reranker:
    try:
        from app.nlp.retrieval_transformer import CrossEncoder
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _dependency_missing("PyTorch/transformers") from exc
    try:
        return CrossEncoder(name)
    except Exception as exc:
        raise _http_error(503, "RETRIEVAL_INVALID", f"Could not load the reranker {name}: {exc}") from exc


@lru_cache(maxsize=2)
def _load_kb(path_str: str, mtime_ns: int) -> tuple[list[dict[str, Any]], str]:
    path = Path(path_str)
    try:
        return load_kb(path), file_sha256(path)
    except (OSError, ValueError) as exc:
        raise _http_error(503, "RETRIEVAL_INVALID", f"Could not load the knowledge base: {exc}") from exc


def _kb() -> tuple[list[dict[str, Any]], str, int]:
    path = kb_path()
    if not path.exists():
        raise _not_built("The knowledge base", path)
    mtime = path.stat().st_mtime_ns
    entries, sha = _load_kb(str(path), mtime)
    return entries, sha, mtime


@lru_cache(maxsize=2)
def _load_tfidf(kb_mtime_ns: int) -> TfidfRetriever:
    try:
        return TfidfRetriever(_kb()[0])
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _dependency_missing("scikit-learn") from exc


@lru_cache(maxsize=1)
def _load_embedding(kb_mtime_ns: int, index_mtime_ns: int) -> EmbeddingRetriever:
    kb, sha, _ = _kb()
    directory = _retrieval_dir()
    try:
        meta = json.loads((directory / META_FILE).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise _http_error(503, "RETRIEVAL_INVALID", f"Could not read {META_FILE}: {exc}") from exc
    if meta.get("kb_sha256") != sha:
        raise _http_error(503, "RETRIEVAL_INVALID",
                          "The embedding index was built from a different knowledge base. "
                          "Run `python -m scripts.retrieval` again.")
    try:
        import faiss
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _dependency_missing("faiss-cpu") from exc
    try:
        index = faiss.read_index(str(directory / INDEX_FILE))
    except Exception as exc:
        raise _http_error(503, "RETRIEVAL_INVALID", f"Could not read the FAISS index: {exc}") from exc
    if index.ntotal != len(kb):
        raise _http_error(503, "RETRIEVAL_INVALID", "The FAISS index and the knowledge base differ in size.")
    return EmbeddingRetriever(kb, index, load_encoder(meta["encoder"]))


@lru_cache(maxsize=1)
def _load_reranker(name: str) -> Reranker:
    return load_reranker(name)


def clear_caches() -> None:
    for loader in (_load_kb, _load_tfidf, _load_embedding, _load_reranker):
        loader.cache_clear()


def get_retriever(method: str) -> Retriever:
    with _LOCK:
        _, _, kb_mtime = _kb()
        if method == "tfidf":
            return _load_tfidf(kb_mtime)
        index_path = _retrieval_dir() / INDEX_FILE
        if not index_path.exists() or not (_retrieval_dir() / META_FILE).exists():
            raise _not_built("The embedding index", index_path)
        embedding = _load_embedding(kb_mtime, index_path.stat().st_mtime_ns)
        if method == "embedding":
            return embedding
        meta = json.loads((_retrieval_dir() / META_FILE).read_text(encoding="utf-8"))
        if not meta.get("reranker"):
            raise _http_error(503, "RETRIEVAL_NOT_BUILT",
                              "No reranker was built. Run `python -m scripts.retrieval` and check its output.")
        return RerankRetriever(embedding.kb, embedding, _load_reranker(meta["reranker"]))


# --- public API ---------------------------------------------------------------------------------

def knowledge_base() -> list[dict[str, Any]]:
    """The loaded knowledge-base entries (for callers that need a hit's sibling advisory lines)."""
    return _kb()[0]


def search(req: RetrievalRequest) -> RetrievalResponse:
    retriever = get_retriever(req.method)  # loading happens before the timer so latency is search only
    normalized = normalize(req.query)
    started = time.perf_counter()
    found = retriever.search(normalized, req.top_k, req.category)
    latency = (time.perf_counter() - started) * 1000
    terms = query_terms(normalized)
    return RetrievalResponse(
        query=req.query, normalized_query=normalized, method=req.method,
        results=[_to_hit(retriever.kb[row], rank, score, terms) for rank, (row, score) in enumerate(found, start=1)],
        latency_ms=round(latency, 2), score_kind=SCORE_KINDS[req.method], mock=False,
    )


def metrics(req: RetrievalMetricsRequest) -> RetrievalMetricsResponse:
    path = _retrieval_dir() / METRICS_FILE
    if not path.exists():
        raise _not_built("Retrieval metrics", path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        warning = payload.get("warning")
        kb = kb_path()
        if kb.exists() and payload.get("kb_sha256") and payload["kb_sha256"] != file_sha256(kb):
            warning = (f"{warning or ''} The knowledge base changed after these metrics were computed; "
                       "run `python -m scripts.retrieval` again.").strip()
        return RetrievalMetricsResponse(
            built_at=payload.get("built_at"), kb=payload["kb"], models=payload["models"],
            methods=payload["methods"], failures=payload.get("failures", []),
            method_errors=payload.get("method_errors", {}), warning=warning, mock=False,
        )
    except (KeyError, json.JSONDecodeError, ValidationError) as exc:
        raise _http_error(503, "RETRIEVAL_INVALID", f"{METRICS_FILE} is invalid: {exc}") from exc
