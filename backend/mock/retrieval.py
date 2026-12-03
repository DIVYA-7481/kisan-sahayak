import math
from collections import Counter
from typing import Optional

from app.nlp.hindi_text import content_tokens, normalize, split_sentences
from app.schemas.common import Hit, SourceRef
from app.schemas.retrieval import RetrievalRequest, RetrievalResponse
from mock import embeddings as m_emb
from mock import intent as m_intent
from mock.data import DOCS

_LATENCY_MS = {"tfidf": 3.1, "embedding": 11.8, "transformer": 142.6}  # simulated

_INDEX = [(d, Counter(content_tokens(d["title"])), Counter(content_tokens(d["text"]))) for d in DOCS]
_DF: Counter = Counter()
for _, _t, _x in _INDEX:
    _DF.update(set(_t) | set(_x))


def _idf(token: str) -> float:
    return math.log((len(DOCS) + 1) / (_DF.get(token, 0) + 1)) + 1


def _raw(weights: dict[str, float], title_tf: Counter, text_tf: Counter) -> float:
    return sum(w * (2 * title_tf.get(t, 0) + text_tf.get(t, 0)) * _idf(t) for t, w in weights.items())


def _truncate(text: str, limit: int = 160) -> str:
    if len(text) <= limit:
        return text
    out = ""
    for word in text.split(" "):
        if len(out) + len(word) + 1 > limit:
            break
        out = f"{out} {word}".strip()
    return out + "…"


def best_sentences(text: str, query: str, n: int = 3) -> list[str]:
    """Top-n sentences by query-token overlap, returned in original order."""
    sentences = split_sentences(text)
    q = set(content_tokens(query))
    scored = [(len(q & set(content_tokens(s))), -i, s) for i, s in enumerate(sentences)]
    top = sorted(scored, reverse=True)[:n]
    return [s for _, _, s in sorted(top, key=lambda x: -x[1])]


def search_docs(query: str, method: str, top_k: int = 5, category: Optional[str] = None) -> list[Hit]:
    q = content_tokens(normalize(query))
    weights = {t: 1.0 for t in q}
    if method in ("embedding", "transformer"):  # simulate semantic expansion with embedding neighbours
        for t in q:
            for word, sim in m_emb.lookup(t):
                if sim >= 0.7 and word not in weights:
                    weights[word] = round(0.5 * sim, 3)
    intent_label = m_intent.classify(query)[0] if method == "transformer" else None

    scored = []
    for doc, title_tf, text_tf in _INDEX:
        if category and doc["category"] != category:
            continue
        raw = _raw(weights, title_tf, text_tf)
        if raw <= 0:
            continue
        if method == "tfidf":
            score = raw / (raw + 6)
        elif method == "embedding":
            score = min(0.99, raw / (raw + 7) + 0.08)
        else:  # transformer re-ranker: sharper scores, intent and title bonuses
            score = 1 / (1 + math.exp(-(raw - 5) / 2.5))
            if doc["category"] == intent_label:
                score += 0.12
            if any(t in title_tf for t in q):
                score += 0.05
            score = min(0.99, score)
        scored.append((score, doc))

    scored.sort(key=lambda x: (-x[0], x[1]["doc_id"]))
    hits = []
    for rank, (score, doc) in enumerate(scored[:top_k], start=1):
        hits.append(Hit(
            doc_id=doc["doc_id"], rank=rank, score=round(score, 4), title=doc["title"],
            snippet=_truncate(best_sentences(doc["text"], query, 1)[0]),
            category=doc["category"],
            source=SourceRef(**doc["source"], doc_id=doc["doc_id"], title=doc["title"]),
        ))
    return hits


def search(req: RetrievalRequest) -> RetrievalResponse:
    return RetrievalResponse(
        query=req.query, normalized_query=normalize(req.query), method=req.method,
        results=search_docs(req.query, req.method, req.top_k, req.category),
        latency_ms=_LATENCY_MS[req.method], mock=True,
    )
