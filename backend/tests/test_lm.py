import json
import math
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.nlp.ngram import EOS, NUM, UNK, NGramLM, build_vocab, lm_tokens  # noqa: E402
from scripts.lm.train import TrainingError, train_language_models  # noqa: E402

client = TestClient(app)
P = "/api/v1"
SENTENCES = [
    ["गेहूं", "की", "फसल", "में", "रतुआ", "रोग", "है"],
    ["धान", "की", "फसल", "में", "झुलसा", "रोग", "है"],
    ["गेहूं", "की", "बुवाई", "करें"],
    ["धान", "की", "रोपाई", "करें"],
    ["सरसों", "में", "माहू", "कीट", "है"],
]
DOCS = [
    "गेहूं की फसल में पीला रतुआ रोग होता है। गेहूं के पत्तों पर पीले धब्बे दिखाई देते हैं। गेहूं की बुवाई अक्टूबर में करें।",
    "धान की फसल में झुलसा रोग होता है। धान के खेत में पानी भरा रहता है। धान की रोपाई जून में करें।",
    "सरसों की बुवाई सिंचाई के साथ करें। सरसों में माहू कीट लगता है। सरसों के बीज अच्छे होते हैं।",
    "टमाटर की फसल में झुलसा रोग होता है। टमाटर के पौधों पर धब्बे दिखते हैं। टमाटर की नर्सरी तैयार करें।",
    "यूरिया खाद गेहूं की फसल के लिए डालें। यूरिया की मात्रा अधिक न करें। खाद और पानी संतुलित रखें।",
    "कीटनाशक का छिड़काव सावधानी से करें। कीटनाशक की 2 मि.ली. मात्रा प्रति लीटर पानी में डालें।",
    "गेहूं और धान दोनों अनाज की फसलें हैं। गेहूं और सरसों रबी की फसलें हैं। टमाटर सब्जी की फसल है।",
]


def _write_docs(path: Path, docs=DOCS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for index, text in enumerate(docs):
            handle.write(json.dumps({"id": f"doc-{index}", "text": text}, ensure_ascii=False) + "\n")


@pytest.mark.parametrize("order", [1, 2, 3, 4])
@pytest.mark.parametrize("smoothing", ["kn", "addk"])
def test_every_conditional_distribution_sums_to_one(order, smoothing):
    model = NGramLM(order, build_vocab(SENTENCES, min_count=1), smoothing=smoothing).fit(SENTENCES)
    for history in ([], ["गेहूं"], ["गेहूं", "की"], ["अज्ञात", "शब्द", "की"]):
        total = sum(prob for _, prob in model.next_distribution(history))
        assert total == pytest.approx(1.0, abs=1e-9)


def test_kneser_ney_prefers_seen_continuations():
    model = NGramLM(3, build_vocab(SENTENCES, min_count=1)).fit(SENTENCES)
    assert model.prob("फसल", ["गेहूं", "की"]) > model.prob("रोपाई", ["गेहूं", "की"])
    assert model.prob("अज्ञात", ["की"]) == model.prob(UNK, ["की"]) > 0


def test_higher_orders_fit_training_data_better():
    vocab = build_vocab(SENTENCES, min_count=1)
    unigram = NGramLM(1, vocab).fit(SENTENCES).perplexity(SENTENCES)
    trigram = NGramLM(3, vocab).fit(SENTENCES).perplexity(SENTENCES)
    assert trigram < unigram


def test_lm_tokens_collapse_numbers_and_drop_punctuation():
    assert lm_tokens("यूरिया 2.5 कि.ग्रा. डालें।") == ["यूरिया", NUM, "कि.ग्रा.", "डालें"]


@pytest.fixture
def trained_lm(tmp_path, monkeypatch):
    pytest.importorskip("torch")
    docs = tmp_path / "cleaned" / "docs.jsonl"
    _write_docs(docs)
    metadata = train_language_models(docs, tmp_path / "models" / "lm", epochs=3, hidden_dim=16, emb_dim=8)
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "models"))
    monkeypatch.setenv("USE_MOCK_LM", "false")
    get_settings.cache_clear()
    try:
        yield metadata
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_training_writes_all_models_and_a_loss_curve(trained_lm):
    assert [row["model"] for row in trained_lm["evaluation"]] == ["unigram", "bigram", "trigram", "fourgram", "lstm"]
    assert all(math.isfinite(row["test_perplexity"]) for row in trained_lm["evaluation"])
    assert len(trained_lm["loss_curve"]) == 3
    assert trained_lm["corpus"]["small_corpus"] is True
    split = trained_lm["corpus"]
    assert split["train_sentences"] + split["val_sentences"] + split["test_sentences"] == split["num_sentences"]


def test_real_perplexity_table_and_text_scores(trained_lm):
    r = client.post(f"{P}/lm/perplexity", json={"text": "गेहूं की फसल में रोग है।", "models": ["trigram", "lstm"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mock"] is False
    assert len(body["evaluation"]) == 5 and body["loss_curve"]
    assert [result["model"] for result in body["results"]] == ["trigram", "lstm"]
    assert body["results"][0]["token_scores"][-1]["boundary"] is True

    table_only = client.post(f"{P}/lm/perplexity", json={}).json()
    assert table_only["results"] == [] and len(table_only["evaluation"]) == 5


@pytest.mark.parametrize("model", ["bigram", "fourgram", "lstm"])
def test_real_generate_returns_sorted_top_k(trained_lm, model):
    r = client.post(f"{P}/lm/generate", json={"text": "गेहूं की", "model": model, "top_k": 5, "num_words": 4})
    assert r.status_code == 200, r.text
    body = r.json()
    probs = [c["prob"] for c in body["candidates"]]
    assert len(probs) == 5 and probs == sorted(probs, reverse=True) and probs[0] <= 1
    assert all(c["token"] != UNK for c in body["candidates"])
    assert body["context"] == ["गेहूं", "की"]
    assert 1 <= len(body["continuation"]) <= 4
    if body["continuation"][-1]["token"] != EOS:
        assert len(body["continuation"]) == 4


def test_seed_ending_a_sentence_resets_the_context(trained_lm):
    body = client.post(f"{P}/lm/generate", json={"text": "गेहूं की फसल है।", "model": "trigram"}).json()
    assert body["context"] == []


def test_real_score_flags_oov_tokens(trained_lm):
    r = client.post(f"{P}/lm/score", json={"text": "गेहूं की क्षक्षक्ष फसल", "model": "trigram"})
    assert r.status_code == 200, r.text
    body = r.json()
    tokens = body["tokens"]
    assert [t["token"] for t in tokens] == ["गेहूं", "की", "क्षक्षक्ष", "फसल", EOS]
    assert tokens[2]["oov"] is True and body["num_oov"] == 1
    assert body["perplexity"] == pytest.approx(math.exp(-body["avg_log_prob"]), rel=1e-3)


def test_missing_models_return_503(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "nothing"))
    monkeypatch.setenv("USE_MOCK_LM", "false")
    get_settings.cache_clear()
    try:
        r = client.post(f"{P}/lm/score", json={"text": "गेहूं की फसल"})
        assert r.status_code == 503
        assert r.json()["detail"]["code"] == "LM_NOT_TRAINED"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_mock_generate_and_score_shapes():
    gen = client.post(f"{P}/lm/generate", json={"text": "गेहूं की फसल में", "model": "lstm", "top_k": 3}).json()
    assert gen["mock"] is True and len(gen["candidates"]) == 3
    score = client.post(f"{P}/lm/score", json={"text": "गेहूं की फसल में रोग है", "model": "trigram"}).json()
    assert score["mock"] is True and score["tokens"][-1]["boundary"] is True


def test_training_rejects_a_tiny_corpus(tmp_path):
    docs = tmp_path / "docs.jsonl"
    _write_docs(docs, ["गेहूं की फसल।"])
    with pytest.raises(TrainingError):
        train_language_models(docs, tmp_path / "lm", neural=False)
