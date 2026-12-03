import math
from collections import Counter
from typing import Optional

from app.nlp.hindi_text import content_tokens, normalize, split_sentences
from app.nlp.retrieval import SCORE_KINDS, find_matches, query_terms
from app.schemas.common import Hit, SourceRef
from app.schemas.retrieval import (
    RetrievalHit,
    RetrievalMetricsRequest,
    RetrievalMetricsResponse,
    RetrievalRequest,
    RetrievalResponse,
)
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


def _as_retrieval_hit(hit: Hit, terms: list[str]) -> RetrievalHit:
    spans, matched = find_matches(terms, hit.snippet)
    return RetrievalHit(
        **hit.model_dump(), question=hit.title, answer=hit.snippet, origin="advisory",
        matched_terms=[t for t in terms if t in matched],
        highlights=[{"field": "answer", "start": s, "end": e} for s, e in spans],
    )


def search(req: RetrievalRequest) -> RetrievalResponse:
    terms = query_terms(normalize(req.query))
    hits = search_docs(req.query, req.method, req.top_k, req.category)
    return RetrievalResponse(
        query=req.query, normalized_query=normalize(req.query), method=req.method,
        results=[_as_retrieval_hit(hit, terms) for hit in hits],
        latency_ms=_LATENCY_MS[req.method], score_kind=SCORE_KINDS[req.method], mock=True,
    )


_AGG = {
    "tfidf": (0.54, 0.73, 0.79, 0.65),
    "embedding": (0.62, 0.81, 0.87, 0.72),
    "transformer": (0.71, 0.85, 0.87, 0.78),
}
_LABELS = {
    "tfidf": ("TF-IDF (word + char n-gram)", "Lexical: cosine over word and character n-gram TF-IDF vectors."),
    "embedding": ("Embedding + FAISS", "Dense: multilingual sentence encoder with exact inner-product search."),
    "transformer": ("Embedding + cross-encoder", "Embedding top-10 reordered by a cross-encoder."),
}


def metrics(req: RetrievalMetricsRequest) -> RetrievalMetricsResponse:
    def aggregate(r1: float, r3: float, r5: float, mrr: float, n: int = 52) -> dict:
        return {"n": n, "recall_at_1": r1, "recall_at_3": r3, "recall_at_5": r5, "mrr": mrr}

    methods = [
        {**aggregate(*_AGG[m]), "method": m, "label": _LABELS[m][0], "description": _LABELS[m][1],
         "latency": {"mean_ms": _LATENCY_MS[m], "p50_ms": _LATENCY_MS[m], "p95_ms": round(_LATENCY_MS[m] * 1.6, 1)},
         "by_type": {"lexical": aggregate(*_AGG[m], n=20), "paraphrase": aggregate(*_AGG[m], n=18)}}
        for m in ("tfidf", "embedding", "transformer")
    ]
    failures = [{
        "id": "q-mock", "query": "गेहूं पर जंग जैसा पीला चूर्ण", "type": "paraphrase",
        "gold": [{"id": "gehu-pila-ratua-mock#1", "question": "गेहूं में पीला रतुआ रोग का प्रकोप",
                  "answer": "गेहूं की पत्तियों पर पीली धारियां दिखाई देती हैं।"}],
        "outcomes": [
            {"method": m, "rank": rank, "top": [
                {"id": "x", "question": "नमूना परिणाम", "score": 0.2, "is_gold": False}]}
            for m, rank in (("tfidf", None), ("embedding", 2), ("transformer", 1))
        ],
    }]
    return RetrievalMetricsResponse(
        built_at=None,
        kb={"num_entries": 142, "by_origin": {"advisory": 34, "kcc": 3, "seed": 105},
            "by_category": {"disease": 53, "price": 19, "scheme": 26, "weather": 17, "general": 27},
            "eval_questions": 52, "eval_by_type": {"lexical": 20, "paraphrase": 18, "keyword": 6, "hinglish": 8}},
        models={"encoder": "mock", "reranker": "mock", "embedding_dim": 384, "index": "mock", "rerank_depth": 10},
        methods=methods, failures=failures,
        warning="नमूना मेट्रिक्स (mock): ये किसी वास्तविक मूल्यांकन के माप नहीं हैं।", mock=True,
    )
