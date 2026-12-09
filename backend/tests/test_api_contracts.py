import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

client = TestClient(app)
P = "/api/v1"
RUST = "गेहूं की पत्तियों पर पीली धारियां दिख रही हैं"
SUMMARY_TEXT = (
    "गेहूं की फसल में पीला रतुआ रोग होने पर पत्तियों पर पीली धारियां दिखाई देती हैं। "
    "ठंडा और नम मौसम रोग के फैलाव के लिए अनुकूल होता है। "
    "रोग दिखते ही प्रोपिकोनाज़ोल की 1 मि.ली. मात्रा प्रति लीटर पानी में घोलकर छिड़काव करें। "
    "आवश्यकता होने पर 15 दिन बाद छिड़काव दोहराएं।"
)

CASES = [
    ("/corpus/stats", {"top_n": 5}),
    ("/embeddings/neighbors", {"word": "गेहूं", "model": "fasttext", "top_k": 5}),
    ("/embeddings/analogy", {"positive": ["गेहूं", "धान"], "negative": ["सिंचाई"], "top_k": 5}),
    ("/embeddings/project", {"model": "fasttext", "method": "pca", "top_n": 50}),
    ("/embeddings/compare", {"word": "टमाटर", "top_k": 5}),
    ("/lm/perplexity", {"text": RUST, "models": ["trigram", "lstm"]}),
    ("/lm/generate", {"text": "गेहूं की फसल में", "model": "trigram"}),
    ("/lm/score", {"text": RUST, "model": "bigram"}),
    ("/ner/predict", {"text": RUST}),
    ("/ner/compare", {"text": RUST}),
    ("/ner/metrics", {}),
    ("/intent/predict", {"text": RUST}),
    ("/intent/metrics", {}),
    ("/retrieval/search", {"query": RUST, "method": "tfidf"}),
    ("/retrieval/metrics", {}),
    ("/chat", {"message": RUST}),
    ("/mandi/price", {"crop": "गेहूं", "days": 7}),
    ("/schemes/search", {"query": "फसल बीमा"}),
    ("/summarize", {"text": SUMMARY_TEXT, "max_sentences": 2}),
    ("/evaluation/summary", {"include_examples": True}),
]


def test_health():
    r = client.get(f"{P}/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["use_mock"] is True
    assert set(body["mock_modules"]) >= {"corpus", "ner", "chat", "summarize", "evaluation"}


@pytest.mark.parametrize("path,body", CASES)
def test_every_endpoint_serves_mock(path, body):
    r = client.post(P + path, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["mock"] is True


def test_embedding_neighbors_do_not_repeat_the_query():
    body = client.post(
        f"{P}/embeddings/neighbors",
        json={"word": "गेहूं", "model": "fasttext", "top_k": 5},
    ).json()
    assert body["neighbors"]
    assert all(neighbor["word"] != "गेहूं" for neighbor in body["neighbors"])


@pytest.mark.parametrize("method", ["tfidf", "embedding", "transformer"])
def test_retrieval_methods(method):
    r = client.post(f"{P}/retrieval/search", json={"query": RUST, "method": method, "top_k": 3})
    body = r.json()
    assert body["method"] == method and len(body["results"]) >= 1
    if method == "tfidf":
        assert body["results"][0]["doc_id"] == "D001"


def test_ner_entities():
    r = client.post(f"{P}/ner/predict", json={"text": "पंजाब में गेहूं की पत्तियों पर पीला रतुआ दिख रहा है"})
    found = {(e["text"], e["label"]) for e in r.json()["entities"]}
    assert {("पंजाब", "LOCATION"), ("गेहूं", "CROP"), ("पत्तियों", "PLANT_PART"),
            ("पीला रतुआ", "DISEASE")} <= found


@pytest.mark.parametrize("text,expected", [
    ("आज गेहूं का मंडी भाव क्या है", "price"),
    ("कल बारिश और ओले गिरने की संभावना है", "weather"),
    ("पीएम किसान योजना की किस्त कब आएगी", "scheme"),
    ("नमस्ते", "general"),
])
def test_intents(text, expected):
    assert client.post(f"{P}/intent/predict", json={"text": text}).json()["intent"] == expected


def test_chat_disease_and_price():
    d = client.post(f"{P}/chat", json={"message": RUST + ", क्या करें?"}).json()
    assert d["intent"] == "disease" and d["sources"] and d["follow_ups"] and d["disclaimer"]
    p = client.post(f"{P}/chat", json={"message": "आज गेहूं का मंडी भाव क्या है"}).json()
    assert p["intent"] == "price" and "₹" in p["reply_hi"] and p["disclaimer"] in p["reply_hi"]


def test_mandi_unknown_crop_is_404():
    assert client.post(f"{P}/mandi/price", json={"crop": "xyzzy"}).status_code == 404


def test_validation_error_is_422():
    assert client.post(f"{P}/ner/predict", json={"text": "   "}).status_code == 422


def test_summarize_respects_max_sentences():
    body = client.post(f"{P}/summarize", json={"text": SUMMARY_TEXT, "max_sentences": 2}).json()
    assert body["num_sentences_in"] == 4 and body["num_sentences_out"] == 2


@pytest.fixture
def real_mode(monkeypatch):
    monkeypatch.setenv("USE_MOCK", "false")
    get_settings.cache_clear()
    yield
    monkeypatch.undo()
    get_settings.cache_clear()


def test_501_when_mock_off_and_no_real_impl(real_mode):
    from fastapi import HTTPException

    from app.deps import dispatch

    with pytest.raises(HTTPException) as raised:
        dispatch("evaluation", lambda req: None, None)
    assert raised.value.status_code == 501
    assert raised.value.detail["code"] == "NOT_IMPLEMENTED"
