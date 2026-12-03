import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.nlp.intent_data import INTENTS, load_seed, stratified_split, word_tokens  # noqa: E402
from scripts.intent.train import train_intent  # noqa: E402

client = TestClient(app)
P = "/api/v1"
SEED = ROOT / "data" / "intents" / "intent_seed.tsv"


def test_seed_dataset_meets_the_brief():
    rows = load_seed(SEED)
    assert len(rows) >= 150
    assert {row["intent"] for row in rows} == set(INTENTS)
    assert {row["style"] for row in rows} == {"dev", "hin", "mix"}
    for intent in INTENTS:
        assert sum(row["intent"] == intent for row in rows) >= 20


def test_style_tags_match_the_script_of_the_text():
    for row in load_seed(SEED):
        has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in row["text"])
        has_latin = any("a" <= ch.lower() <= "z" for ch in row["text"])
        if row["style"] == "hin":
            assert has_latin and not has_devanagari, row["text"]
        elif row["style"] == "dev":
            assert has_devanagari and not has_latin, row["text"]
        else:
            assert has_devanagari and has_latin, row["text"]


def test_stratified_split_keeps_every_intent_in_both_parts():
    rows = load_seed(SEED)
    train, test = stratified_split(rows, 0.2, seed=1)
    assert len(train) + len(test) == len(rows)
    assert {row["id"] for row in train}.isdisjoint(row["id"] for row in test)
    assert {row["intent"] for row in train} == {row["intent"] for row in test} == set(INTENTS)


def test_word_tokens_keep_devanagari_words_whole():
    assert word_tokens("पत्तियाँ Mandi का भाव?") == ["पत्तियाँ", "mandi", "का", "भाव"]


@pytest.fixture
def trained(tmp_path, monkeypatch):
    pytest.importorskip("sklearn")
    data = tmp_path / "data" / "intents"
    data.mkdir(parents=True)
    shutil.copy(SEED, data / SEED.name)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "models"))
    get_settings.cache_clear()
    metrics = train_intent(data / SEED.name, tmp_path / "models" / "intent", transformer=False)
    monkeypatch.setenv("USE_MOCK_INTENT", "false")
    get_settings.cache_clear()
    try:
        yield metrics
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_training_writes_metrics_for_the_baseline(trained):
    assert trained["dataset"]["num_examples"] >= 150
    assert set(trained["models"]) == {"tfidf_lr"}
    result = trained["models"]["tfidf_lr"]
    assert result["accuracy"] > 0.5  # far above the 0.2 chance level; the exact value is data dependent
    matrix = result["confusion"]["matrix"]
    assert sum(map(sum, matrix)) == trained["dataset"]["test_examples"]
    assert len(result["misclassified"]) == trained["dataset"]["test_examples"] - sum(matrix[i][i] for i in range(5))
    assert trained["transformer_error"] and trained["warning"]


def test_real_predict_returns_probabilities_for_every_class(trained):
    r = client.post(f"{P}/intent/predict", json={"text": "आज गेहूं का मंडी भाव क्या है"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mock"] is False and body["intent"] == "price"
    assert set(body["scores"]) == set(INTENTS)
    assert sum(body["scores"].values()) == pytest.approx(1.0, abs=0.01)
    assert body["confidence"] == max(body["scores"].values())
    assert body["matched_keywords"]


def test_real_predict_handles_hinglish_and_missing_transformer(trained):
    body = client.post(f"{P}/intent/predict", json={"text": "kal baarish hogi ya nahi"}).json()
    assert body["intent"] == "weather"
    r = client.post(f"{P}/intent/predict", json={"text": "kal baarish hogi ya nahi", "model": "muril"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "INTENT_NOT_TRAINED"


def test_real_metrics_endpoint(trained):
    body = client.post(f"{P}/intent/metrics", json={}).json()
    assert body["mock"] is False and [m["model"] for m in body["models"]] == ["tfidf_lr"]
    assert body["models"][0]["cross_validation"]["folds"] == 5
    assert body["dataset"]["test_examples"] == sum(body["dataset"]["test_label_counts"].values())


def test_untrained_real_mode_returns_503(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_MOCK_INTENT", "false")
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "none"))
    get_settings.cache_clear()
    try:
        for path, body in (("/intent/predict", {"text": "नमस्ते"}), ("/intent/metrics", {})):
            r = client.post(P + path, json=body)
            assert r.status_code == 503 and r.json()["detail"]["code"] == "INTENT_NOT_TRAINED"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_mock_metrics_shape():
    body = client.post(f"{P}/intent/metrics", json={}).json()
    assert body["mock"] is True and len(body["models"]) == 2
    for model in body["models"]:
        assert len(model["confusion"]["matrix"]) == 5 and len(model["per_class"]) == 5
