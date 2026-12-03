import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.nlp import retrieval, summarize
from app.schemas.summarize import SummarizeRequest

client = TestClient(app)
TEXT = (
    "गेहूं की पत्तियों पर पीली धारियां और पाउडर जैसा पदार्थ दिखाई देता है। "
    "यह पीला रतुआ रोग है। "
    "रोग के लक्षण पत्तियों पर छोटे पीले धब्बों से शुरू होते हैं और बाद में लंबी धारियां बन जाती हैं। "
    "अधिक नमी में रोग तेजी से फैलता है। "
    "रोग दिखते ही प्रोपिकोनाज़ोल का छिड़काव करें। "
    "बाजार में आज मंडी भाव स्थिर रहा।"
)


@pytest.fixture
def real_summarize(monkeypatch):
    monkeypatch.setenv("USE_MOCK_SUMMARIZE", "false")
    get_settings.cache_clear()
    try:
        yield
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_pagerank_ranks_the_hub_of_a_star_graph_highest():
    similarity = np.zeros((4, 4))
    similarity[0, 1:] = similarity[1:, 0] = 1.0  # sentence 0 is linked to all the others
    rank = summarize._pagerank(similarity, None)
    assert rank.argmax() == 0 and rank.sum() == pytest.approx(1.0)


def test_pagerank_survives_a_sentence_with_no_links():
    similarity = np.zeros((3, 3))
    similarity[0, 1] = similarity[1, 0] = 1.0  # sentence 2 is isolated (a dangling node)
    rank = summarize._pagerank(similarity, None)
    assert np.isfinite(rank).all() and rank.sum() == pytest.approx(1.0)


def test_query_bias_pulls_the_summary_toward_the_query():
    # Three mutually similar rust sentences form the hub; the market sentence is the odd one out.
    sentences = [
        "गेहूं में पीला रतुआ रोग लगता है।",
        "पीला रतुआ रोग में गेहूं की पत्तियां पीली पड़ती हैं।",
        "गेहूं के पीला रतुआ रोग पर छिड़काव करें।",
        "बाजार में आज मंडी भाव स्थिर रहा।",
    ]
    plain = summarize.score_sentences(sentences)
    biased = summarize.score_sentences(sentences, query="मंडी भाव")
    # Only 15% of the walk teleports, so the hub still wins; the bias lifts the odd sentence, not above it.
    assert int(np.argmax(plain)) != 3 and biased[3] > 2 * plain[3]


def test_summary_keeps_reading_order_and_respects_max_sentences():
    body = summarize.summarize(SummarizeRequest(text=TEXT, max_sentences=3))
    assert body.num_sentences_in == 6 and body.num_sentences_out == 3
    picked = [s.index for s in body.sentences if s.selected]
    assert picked == sorted(picked)
    assert body.summary == " ".join(s.text for s in body.sentences if s.selected)
    assert body.summary_words < body.original_words and body.summary_chars < body.original_chars
    assert body.compression_ratio == pytest.approx(body.summary_words / body.original_words, abs=1e-3)


def test_short_text_is_returned_whole_with_a_note():
    body = summarize.summarize(SummarizeRequest(text="रोग दिखते ही छिड़काव करें।", max_sentences=3))
    assert body.num_sentences_out == 1 and body.compression_ratio == 1.0 and "nothing was dropped" in body.note


def test_embedding_method_uses_the_retrieval_encoder(monkeypatch):
    class FakeEncoder:
        def encode_passages(self, texts):
            vectors = np.eye(len(texts), len(texts))
            vectors[:, 0] += 0.5  # everything leans toward sentence 0, so it becomes the hub
            return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

        def encode_queries(self, texts):
            return self.encode_passages(texts)[:1]

    class FakeRetriever:
        encoder = FakeEncoder()

    monkeypatch.setattr(retrieval, "get_retriever", lambda method: FakeRetriever())
    body = summarize.summarize(SummarizeRequest(text=TEXT, max_sentences=2, method="embedding"))
    assert body.method == "embedding" and body.num_sentences_out == 2
    assert body.sentences[0].selected


def test_endpoint_in_real_mode(real_summarize):
    body = client.post("/api/v1/summarize", json={"text": TEXT, "max_sentences": 2}).json()
    assert body["mock"] is False and body["num_sentences_out"] == 2
    assert client.post("/api/v1/summarize", json={"text": TEXT, "method": "abstractive"}).status_code == 422
