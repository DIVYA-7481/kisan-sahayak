import json
import sys
import zlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.nlp import retrieval  # noqa: E402
from app.nlp.intent_data import INTENTS, word_tokens  # noqa: E402
from app.nlp.retrieval_eval import aggregate, evaluate, first_gold_rank, percentile  # noqa: E402
from app.nlp.retrieval_kb import EVAL_TYPES, build_kb, load_eval, read_jsonl  # noqa: E402
from scripts.retrieval.train import build_retrieval  # noqa: E402

client = TestClient(app)
P = "/api/v1"
SEED = ROOT / "data" / "retrieval" / "kcc_seed.jsonl"
EVAL = ROOT / "data" / "retrieval" / "eval_questions.jsonl"
DOCS = ROOT / "data" / "cleaned" / "docs.jsonl"

DOC_RUST = {
    "id": "d1", "kind": "txt", "title": "गेहूं में पीला रतुआ", "source": "KVK", "category": "disease", "url": None,
    "meta": {}, "text": "गेहूं में पीला रतुआ\nगेहूं की पत्तियों पर पीली धारियां दिखाई देती हैं।\nप्रोपिकोनाज़ोल का छिड़काव करें।",
}
DOC_PRICE = {
    "id": "d2", "kind": "csv", "title": "सरसों का मंडी भाव क्या है?", "source": "Agmarknet", "category": "price",
    "url": None, "meta": {"crop": "सरसों"}, "text": "सरसों का मंडी भाव क्या है? सरसों का औसत भाव 5,850 रुपये प्रति क्विंटल है।",
}
SEED_ROWS = [
    {"id": "s1", "question": "पीएम किसान योजना में कितना पैसा मिलता है?", "answer": "हर साल 6,000 रुपये तीन किस्तों में।",
     "crop": None, "category": "scheme", "source": "PIB", "url": "https://pmkisan.gov.in/"},
    {"id": "s2", "question": "धान में झोंका रोग का इलाज क्या है?", "answer": "ट्राइसाइक्लाज़ोल का छिड़काव करें।",
     "crop": "धान", "category": "disease", "source": "KVK", "url": None},
    {"id": "s3", "question": "बारिश से पहले कटी फसल कैसे बचाएं?", "answer": "फसल को तिरपाल से ढकें।",
     "crop": None, "category": "weather", "source": "IMD", "url": None},
    {"id": "s4", "question": "मिट्टी की जांच कैसे कराएं?", "answer": "खेत से मिट्टी का नमूना लेकर प्रयोगशाला में दें।",
     "crop": None, "category": "general", "source": "ICAR", "url": None},
]
EVAL_ROWS = [
    {"id": "e1", "query": "पीएम किसान योजना में पैसा कितना मिलता है", "gold_ids": ["s1"], "type": "lexical"},
    {"id": "e2", "query": "धान का झोंका रोग", "gold_ids": ["s2"], "type": "lexical"},
    {"id": "e3", "query": "गेहूं की पत्तियों पर पीली धारियां", "gold_ids": ["d1#1"], "type": "lexical"},
    {"id": "e4", "query": "सरसों का भाव", "gold_ids": ["d2"], "type": "keyword"},
    {"id": "e5", "query": "बारिश में कटी हुई फसल", "gold_ids": ["s3"], "type": "paraphrase"},
]


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


class FakeEncoder:
    """Hashed bag of words: texts that share words get a high cosine, with no model download."""
    name = "fake-encoder"

    def _encode(self, texts):
        import numpy as np

        vectors = np.zeros((len(texts), 64), dtype="float32")
        for row, text in enumerate(texts):
            for token in word_tokens(text):
                vectors[row, zlib.crc32(token.encode()) % 64] += 1
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.where(norms == 0, 1, norms)

    def encode_queries(self, texts):
        return self._encode(texts)

    def encode_passages(self, texts):
        return self._encode(texts)


class ReverseReranker:
    """Scores the *later* candidates higher, so a test can see that reranking changes the order."""
    name = "fake-reranker"

    def score(self, query, passages):
        return [float(i) for i in range(len(passages))]


@pytest.fixture
def small_kb():
    return build_kb([DOC_RUST, DOC_PRICE], SEED_ROWS)


@pytest.fixture
def built(tmp_path, monkeypatch):
    pytest.importorskip("sklearn")
    data = tmp_path / "data"
    write_jsonl(data / "cleaned" / "docs.jsonl", [DOC_RUST, DOC_PRICE])
    write_jsonl(data / "retrieval" / "kcc_seed.jsonl", SEED_ROWS)
    write_jsonl(data / "retrieval" / "eval_questions.jsonl", EVAL_ROWS)
    monkeypatch.setenv("DATA_DIR", str(data))
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "models"))
    monkeypatch.setenv("USE_MOCK_RETRIEVAL", "false")
    get_settings.cache_clear()
    retrieval.clear_caches()
    metrics = build_retrieval(
        data / "cleaned" / "docs.jsonl", data / "retrieval" / "kcc_seed.jsonl",
        data / "retrieval" / "eval_questions.jsonl", data / "cleaned" / "kb.jsonl",
        tmp_path / "models" / "retrieval", dense=False,
    )
    try:
        yield metrics
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
        retrieval.clear_caches()


def test_build_kb_chunks_advisories_and_splits_kcc_rows(small_kb):
    by_id = {entry["id"]: entry for entry in small_kb}
    assert set(by_id) == {"d1#1", "d1#2", "d2", "s1", "s2", "s3", "s4"}
    assert by_id["d1#1"]["question"] == "गेहूं में पीला रतुआ"
    assert by_id["d1#1"]["crop"] == "गेहूं"
    assert by_id["d2"]["answer"] == "सरसों का औसत भाव 5,850 रुपये प्रति क्विंटल है।"
    assert {e["origin"] for e in small_kb} == {"advisory", "kcc", "seed"}


def test_build_kb_rejects_duplicate_ids():
    with pytest.raises(ValueError, match="Duplicate"):
        build_kb([], [SEED_ROWS[0], SEED_ROWS[0]])


def test_load_eval_fails_on_unknown_gold_id(tmp_path):
    path = tmp_path / "eval.jsonl"
    write_jsonl(path, [{"id": "q1", "query": "x", "gold_ids": ["missing"], "type": "lexical"}])
    with pytest.raises(ValueError, match="not in the knowledge base"):
        load_eval({"s1"}, path)


def test_shipped_seed_and_eval_files_meet_the_brief():
    seed = read_jsonl(SEED)
    assert len(seed) >= 100 and len({row["id"] for row in seed}) == len(seed)
    assert all(row["category"] in INTENTS and row["question"] and row["answer"] for row in seed)
    questions = read_jsonl(EVAL)
    assert len(questions) >= 50
    assert {q["type"] for q in questions} == set(EVAL_TYPES)
    ids = {row["id"] for row in seed}
    if DOCS.exists():
        ids |= {entry["id"] for entry in build_kb(read_jsonl(DOCS), [])}
    load_eval(ids, EVAL)  # raises if a gold id is missing


def test_rank_and_aggregate_arithmetic():
    assert first_gold_rank(["a", "b", "c"], {"c", "x"}) == 3
    assert first_gold_rank(["a"], {"z"}) is None
    result = aggregate([1, 3, None, 2])
    assert (result["recall_at_1"], result["recall_at_3"], result["recall_at_5"]) == (0.25, 0.75, 0.75)
    assert result["mrr"] == round((1 + 1 / 3 + 0 + 1 / 2) / 4, 4)
    assert percentile([1, 2, 3, 4], 50) == 2.5


def test_find_matches_handles_inflection_but_not_short_lookalikes():
    spans, matched = retrieval.find_matches(["पत्तियों", "धान"], "पत्तियां सूखीं। धारा बहती है। धान बोएं।")
    text = "पत्तियां सूखीं। धारा बहती है। धान बोएं।"
    assert [text[s:e] for s, e in spans] == ["पत्तियां", "धान"]
    assert matched == {"पत्तियों", "धान"}


def test_tfidf_ranks_the_matching_entry_first_and_honours_category(small_kb):
    pytest.importorskip("sklearn")
    retriever = retrieval.TfidfRetriever(small_kb)
    row, score = retriever.search("धान का झोंका रोग", 3)[0]
    assert small_kb[row]["id"] == "s2" and 0 < score <= 1
    only_price = retriever.search("भाव", 5, category="price")
    assert {small_kb[r]["category"] for r, _ in only_price} == {"price"}


def test_embedding_and_rerank_retrievers_with_fake_models(small_kb):
    pytest.importorskip("faiss")
    encoder = FakeEncoder()
    index = retrieval.make_index(encoder.encode_passages([retrieval.passage_text(e) for e in small_kb]))
    dense = retrieval.EmbeddingRetriever(small_kb, index, encoder)
    best_row, _ = dense.search("धान झोंका रोग इलाज", 3)[0]
    assert small_kb[best_row]["id"] == "s2"

    reranked = retrieval.RerankRetriever(small_kb, dense, ReverseReranker(), depth=4)
    first_stage = [row for row, _ in dense.search("धान झोंका रोग इलाज", 4)]
    assert [row for row, _ in reranked.search("धान झोंका रोग इलाज", 4)] == first_stage[::-1]


def test_evaluate_returns_metrics_latency_and_failures(small_kb):
    pytest.importorskip("sklearn")
    result = evaluate({"tfidf": retrieval.TfidfRetriever(small_kb)}, small_kb, EVAL_ROWS, depth=5)
    tfidf = result["methods"]["tfidf"]
    assert tfidf["n"] == len(EVAL_ROWS) and 0 <= tfidf["mrr"] <= 1
    assert tfidf["latency"]["p95_ms"] >= tfidf["latency"]["p50_ms"] >= 0
    assert set(tfidf["by_type"]) == {"lexical", "keyword", "paraphrase"}
    for failure in result["failures"]:
        assert failure["outcomes"][0]["method"] == "tfidf" and failure["gold"]


def test_search_endpoint_returns_highlighted_hits_and_method_override(built):
    r = client.post(f"{P}/retrieval/search", json={"query": "सरसों का भाव", "method": "embedding", "top_k": 3},
                    params={"method": "tfidf"})
    body = r.json()
    assert r.status_code == 200 and body["method"] == "tfidf" and body["mock"] is False
    top = body["results"][0]
    assert top["doc_id"] == "d2" and top["crop"] == "सरसों" and top["origin"] == "kcc"
    assert "सरसों" in top["matched_terms"]
    first = next(span for span in top["highlights"] if span["field"] == "question")
    assert top["question"][first["start"]:first["end"]] == "सरसों"


def test_dense_methods_return_503_until_the_index_is_built(built):
    r = client.post(f"{P}/retrieval/search", json={"query": "धान", "method": "embedding"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "RETRIEVAL_NOT_BUILT"


def test_dense_methods_work_from_built_artifacts_and_reject_a_stale_index(built, tmp_path, monkeypatch):
    pytest.importorskip("faiss")
    import faiss

    kb = read_jsonl(tmp_path / "data" / "cleaned" / "kb.jsonl")
    encoder = FakeEncoder()
    directory = tmp_path / "models" / "retrieval"
    faiss.write_index(retrieval.make_index(encoder.encode_passages([retrieval.passage_text(e) for e in kb])),
                      str(directory / "faiss.index"))
    meta = {"encoder": "fake", "reranker": "fake", "kb_sha256": retrieval.file_sha256(tmp_path / "data" / "cleaned" / "kb.jsonl")}
    (directory / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    monkeypatch.setattr(retrieval, "load_encoder", lambda name: encoder)
    monkeypatch.setattr(retrieval, "load_reranker", lambda name: ReverseReranker())
    retrieval.clear_caches()

    for method in ("embedding", "transformer"):
        r = client.post(f"{P}/retrieval/search", json={"query": "धान झोंका रोग इलाज", "method": method, "top_k": 2})
        assert r.status_code == 200 and r.json()["results"], method
    assert client.post(f"{P}/retrieval/search", json={"query": "x", "method": "embedding"}).json()["results"][0]["rank"] == 1

    meta["kb_sha256"] = "stale"
    (directory / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    retrieval.clear_caches()
    r = client.post(f"{P}/retrieval/search", json={"query": "धान", "method": "embedding"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "RETRIEVAL_INVALID"


def test_metrics_endpoint_reports_built_methods_and_skipped_ones(built):
    body = client.post(f"{P}/retrieval/metrics", json={}).json()
    assert [m["method"] for m in body["methods"]] == ["tfidf"]
    assert set(body["method_errors"]) == {"embedding", "transformer"}
    assert body["kb"]["num_entries"] == 7 and body["kb"]["eval_questions"] == len(EVAL_ROWS)
    assert body["warning"] and body["mock"] is False


# --- Module 13: demo query on the shipped seed, result invariants and input validation ---------------

DEMO_QUERY = "टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?"


@pytest.fixture(scope="module")
def seed_tfidf():
    """TF-IDF over the tracked seed only, so the test passes on a fresh clone without data/cleaned/."""
    pytest.importorskip("sklearn")
    kb = build_kb([], read_jsonl(SEED))
    return kb, retrieval.TfidfRetriever(kb)


def test_demo_query_retrieves_the_tomato_blight_answer_from_the_seed(seed_tfidf):
    kb, retriever = seed_tfidf
    ranked = retriever.search(DEMO_QUERY, 3)
    top = kb[ranked[0][0]]
    assert top["crop"] == "टमाटर" and top["category"] == "disease"
    assert "झुलसा" in top["answer"]
    assert all(kb[row]["category"] == "disease" for row, _ in ranked[:2])


def test_tfidf_scores_are_sorted_bounded_and_respect_top_k(seed_tfidf):
    kb, retriever = seed_tfidf
    for query in (DEMO_QUERY, "पीएम किसान की किस्त", "बारिश से फसल कैसे बचाएं", "गेहूं का भाव"):
        for top_k in (1, 3, 10):
            ranked = retriever.search(query, top_k)
            scores = [score for _, score in ranked]
            assert 1 <= len(ranked) <= top_k
            assert scores == sorted(scores, reverse=True)
            assert all(-1e-6 <= s <= 1 + 1e-6 for s in scores)
            assert len({row for row, _ in ranked}) == len(ranked)  # no duplicates


def test_category_filter_only_returns_that_category(seed_tfidf):
    kb, retriever = seed_tfidf
    for category in ("scheme", "price", "weather"):
        ranked = retriever.search(DEMO_QUERY, 5, category)
        assert ranked and all(kb[row]["category"] == category for row, _ in ranked)


def test_hinglish_queries_score_below_the_chat_evidence_threshold(seed_tfidf):
    """TF-IDF cannot match Latin-script Hindi against a Devanagari KB (documented gap). What matters for
    safety is that the weak score maps to low evidence, so chat falls back to "ask your KVK" instead of
    answering confidently from an unrelated entry."""
    from app.nlp.chat import CONFIDENCE_THRESHOLD, _EVIDENCE

    _, retriever = seed_tfidf
    _, score = retriever.search("tamatar ke patton par kale dhabbe", 1)[0]
    assert _EVIDENCE["tfidf"](score) < CONFIDENCE_THRESHOLD
    _, demo_score = retriever.search(DEMO_QUERY, 1)[0]
    assert _EVIDENCE["tfidf"](demo_score) >= CONFIDENCE_THRESHOLD


def test_endpoint_hits_have_valid_ranks_and_highlight_offsets(built):
    body = client.post(f"{P}/retrieval/search", json={"query": "गेहूं की पत्तियों पर पीली धारियां", "top_k": 5}).json()
    hits = body["results"]
    assert [hit["rank"] for hit in hits] == list(range(1, len(hits) + 1))
    assert body["score_kind"] and body["latency_ms"] >= 0
    for hit in hits:
        for span in hit["highlights"]:
            field = hit[span["field"]]
            assert 0 <= span["start"] < span["end"] <= len(field)
            assert field[span["start"]:span["end"]].strip()


@pytest.mark.parametrize("body,params", [
    ({"query": ""}, None),
    ({"query": "​"}, None),
    ({"query": "???"}, None),
    ({"query": "क" * 1001}, None),
    ({"query": "धान", "top_k": 0}, None),
    ({"query": "धान", "top_k": 21}, None),
    ({"query": "धान", "category": "fertilizer"}, None),
    ({"query": "धान", "method": "bm25"}, None),
    ({"query": "धान"}, {"method": "bm25"}),   # bad ?method= override
])
def test_invalid_search_requests_are_422(body, params):
    r = client.post(f"{P}/retrieval/search", json=body, params=params)
    assert r.status_code == 422, r.text
    assert isinstance(r.json()["detail"], list)


def test_metrics_accepts_a_missing_body():
    r = client.post(f"{P}/retrieval/metrics")
    assert r.status_code == 200 and r.json()["mock"] is True
