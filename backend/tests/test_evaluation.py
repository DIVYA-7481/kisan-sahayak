import json

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.nlp import corpus as corpus_nlp

client = TestClient(app)
P = "/api/v1"

REQUIRED_LIMITATIONS = {"wrong-advice", "data-bias", "small-data"}
ALL_MODULES = ["corpus", "embeddings", "lm", "ner", "intent", "retrieval"]


def _mock_report(include_examples=True):
    response = client.post(
        f"{P}/evaluation/summary", json={"include_examples": include_examples}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_mock_report_covers_every_module():
    body = _mock_report()
    assert body["mock"] is True
    assert body["schema_version"] == 2
    assert body["available_modules"] == len(ALL_MODULES)
    assert body["missing_modules"] == []
    assert [module["key"] for module in body["modules"]] == ALL_MODULES
    assert {module["status"] for module in body["modules"]} == {"ok"}
    assert all(module["label_hi"] and module["label_en"] for module in body["modules"])

    assert body["corpus"]["num_docs"] > 0 and body["corpus"]["num_tokens"] > 0
    assert body["embeddings"]["probes"] and body["embeddings"]["probe_hit_rate"] is not None
    assert body["lm"]["models"] and body["lm"]["best_test_perplexity"] is not None
    assert body["ner"]["models"] and body["ner"]["best_f1"] is not None
    assert body["intent"]["models"] and body["intent"]["best_accuracy"] is not None
    assert body["retrieval"]["methods"] and body["retrieval"]["best_mrr"] is not None


def test_mock_report_writes_findings_and_required_limitations():
    body = _mock_report()
    finding_ids = {finding["id"] for finding in body["findings"]}
    assert {
        "coverage",
        "corpus-scale",
        "embedding-sanity",
        "lm-perplexity",
        "ner-f1",
        "intent-accuracy",
        "retrieval-quality",
    } <= finding_ids
    assert all(finding["title_en"] and finding["body_hi"] for finding in body["findings"])

    limitation_keys = {limitation["key"] for limitation in body["limitations"]}
    assert REQUIRED_LIMITATIONS <= limitation_keys
    assert {limitation["category"] for limitation in body["limitations"]} >= {
        "wrong_advice",
        "data_bias",
        "small_data",
    }
    for limitation in body["limitations"]:
        assert limitation["title_hi"] and limitation["title_en"]
        assert limitation["body_hi"] and limitation["body_en"]

    assert body["summary_en"] and body["summary_hi"]
    assert "mock" in body["summary_en"].lower()


def test_mock_report_has_report_ready_metrics_and_examples():
    body = _mock_report()
    assert {metric["task"] for metric in body["metrics"]} == set(ALL_MODULES)
    assert body["confusion"]["labels"] and body["confusion"]["matrix"]
    assert {dataset["key"] for dataset in body["datasets"]} >= {
        "corpus_docs",
        "lm_test",
        "ner_test",
        "intent_test",
        "retrieval_eval",
    }
    assert {example["task"] for example in body["error_examples"]} == {
        "intent",
        "retrieval",
    }


def test_mock_report_can_omit_error_examples():
    body = _mock_report(include_examples=False)
    assert body["error_examples"] == []
    assert body["available_modules"] == len(ALL_MODULES)
    assert body["findings"] and body["limitations"]


@pytest.fixture
def partial_real_report(tmp_path, monkeypatch):
    """A real report where corpus has an artifact and the trained modules do not."""
    cleaned = tmp_path / "data" / "cleaned"
    cleaned.mkdir(parents=True)
    stats = {
        "schema_version": 1,
        "metadata": {"generated_at": "2026-01-01T00:00:00+00:00"},
        "documents": [
            {
                "id": "d1",
                "source": "test",
                "category": "general",
                "sentences": [["गेहूं", "की", "फसल"], ["गेहूं", "में", "रोग"]],
                "code_mixed_examples": [],
            }
        ],
    }
    (cleaned / "stats.json").write_text(json.dumps(stats, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "models"))
    monkeypatch.setenv("USE_MOCK", "false")
    get_settings.cache_clear()
    corpus_nlp._read_stats.cache_clear()
    try:
        yield tmp_path
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
        corpus_nlp._read_stats.cache_clear()


def test_real_report_returns_200_when_most_artifacts_are_missing(partial_real_report):
    response = client.post(
        f"{P}/evaluation/summary", json={"include_examples": False}
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["mock"] is False and body["schema_version"] == 2
    assert body["available_modules"] == 1
    assert body["corpus"]["status"] == "ok" and body["corpus"]["num_docs"] == 1
    assert body["embeddings"] is None and body["lm"] is None and body["ner"] is None
    assert body["intent"] is None and body["retrieval"] is None

    statuses = {module["key"]: module["status"] for module in body["modules"]}
    assert statuses == {
        "corpus": "ok",
        "embeddings": "missing",
        "lm": "missing",
        "ner": "missing",
        "intent": "missing",
        "retrieval": "missing",
    }
    assert set(body["missing_modules"]) == {
        "Embeddings",
        "Language models",
        "NER",
        "Intent classification",
        "Retrieval",
    }
    assert set(body["module_errors"]) == set(ALL_MODULES) - {"corpus"}
    assert all(":" in message for message in body["module_errors"].values())

    # The missing modules provide a rebuild hint rather than an empty section.
    hints = {
        module["key"]: module["note_en"]
        for module in body["modules"]
        if module["status"] == "missing"
    }
    assert all("python -m scripts." in hint for hint in hints.values())

    finding_ids = {finding["id"] for finding in body["findings"]}
    assert "coverage" in finding_ids and "corpus-scale" in finding_ids
    assert "1/6" in body["summary_en"]
    assert "corpus" in body["summary_en"].lower()
    assert body["metrics"] and {metric["task"] for metric in body["metrics"]} == {"corpus"}

    limitation_keys = {limitation["key"] for limitation in body["limitations"]}
    assert REQUIRED_LIMITATIONS <= limitation_keys
    measurement = next(item for item in body["limitations"] if item["key"] == "measurement")
    assert "module" in measurement["body_en"].lower()
    assert body["error_examples"] == []


def test_real_report_with_no_artifacts_still_renders(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "models"))
    monkeypatch.setenv("USE_MOCK", "false")
    get_settings.cache_clear()
    corpus_nlp._read_stats.cache_clear()
    try:
        response = client.post(f"{P}/evaluation/summary", json={})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["mock"] is False and body["available_modules"] == 0
        assert len(body["missing_modules"]) == len(ALL_MODULES)
        assert body["corpus"] is None
        assert set(body["module_errors"]) == set(ALL_MODULES)
        assert [finding["id"] for finding in body["findings"]] == ["coverage"]
        assert body["metrics"] == [] and body["confusion"]["labels"] == []
        assert REQUIRED_LIMITATIONS <= {item["key"] for item in body["limitations"]}
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
        corpus_nlp._read_stats.cache_clear()
