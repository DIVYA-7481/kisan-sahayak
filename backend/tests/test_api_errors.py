"""API-wide conventions added in Module 13: one error shape, input hygiene, optional bodies, warm-up."""
import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.config import get_settings
from app.main import app, create_app, warm_models

client = TestClient(app)
P = "/api/v1"


def _is_envelope(detail, code=None):
    return isinstance(detail, dict) and isinstance(detail.get("message"), str) and (
        detail.get("code") == code if code else isinstance(detail.get("code"), str))


def test_unknown_route_and_wrong_method_use_the_error_envelope():
    r = client.post(f"{P}/does-not-exist", json={})
    assert r.status_code == 404 and _is_envelope(r.json()["detail"], "NOT_FOUND")
    r = client.get(f"{P}/chat")
    assert r.status_code == 405 and _is_envelope(r.json()["detail"], "METHOD_NOT_ALLOWED")


def test_domain_not_found_carries_a_specific_code():
    r = client.post(f"{P}/mandi/price", json={"crop": "xyzzy"})
    assert r.status_code == 404 and _is_envelope(r.json()["detail"], "MANDI_CROP_UNKNOWN")
    r = client.post(f"{P}/corpus/stats", json={"source": "NoSuchSource"})
    assert r.status_code == 404 and _is_envelope(r.json()["detail"], "CORPUS_SOURCE_UNKNOWN")


def test_value_error_inside_a_module_is_422_invalid_input(monkeypatch):
    import mock.summarize as mock_summarize

    def boom(req):
        raise ValueError("Text has no sentences after normalization.")

    monkeypatch.setattr(mock_summarize, "summarize", boom)
    r = client.post(f"{P}/summarize", json={"text": "गेहूं"})
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert _is_envelope(detail, "INVALID_INPUT") and detail["module"] == "summarize"


def test_schema_violation_inside_a_module_is_a_500_not_a_client_error(monkeypatch):
    import mock.schemes as mock_schemes

    class Strict(BaseModel):
        n: int

    monkeypatch.setattr(mock_schemes, "search", lambda req: Strict(n="not a number"))
    r = client.post(f"{P}/schemes/search", json={"query": "फसल बीमा"})
    assert r.status_code == 500 and _is_envelope(r.json()["detail"], "INTERNAL_SCHEMA_ERROR")


def test_unhandled_exception_returns_json_500(monkeypatch, caplog):
    import mock.schemes as mock_schemes

    def crash(req):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(mock_schemes, "search", crash)
    quiet = TestClient(app, raise_server_exceptions=False)
    with caplog.at_level(logging.ERROR, logger="kisan.api"):
        r = quiet.post(f"{P}/schemes/search", json={"query": "फसल बीमा"})
    assert r.status_code == 500 and r.headers["content-type"].startswith("application/json")
    detail = r.json()["detail"]
    assert _is_envelope(detail, "INTERNAL_ERROR") and "disk on fire" not in detail["message"]  # no internals leak
    assert "disk on fire" in caplog.text  # ... but they are logged


def test_request_body_over_the_limit_is_413(monkeypatch):
    monkeypatch.setenv("MAX_REQUEST_BYTES", "2000")
    get_settings.cache_clear()
    try:
        small = TestClient(create_app())
        r = small.post(f"{P}/summarize", json={"text": "गेहूं " * 1000})
        assert r.status_code == 413 and _is_envelope(r.json()["detail"], "REQUEST_TOO_LARGE")
        assert small.post(f"{P}/summarize", json={"text": "गेहूं की फसल।"}).status_code == 200
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_413_response_still_carries_cors_headers(monkeypatch):
    monkeypatch.setenv("MAX_REQUEST_BYTES", "100")
    get_settings.cache_clear()
    try:
        small = TestClient(create_app())
        r = small.post(f"{P}/chat", json={"message": "क" * 200}, headers={"Origin": "http://localhost:5173"})
        assert r.status_code == 413
        assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


@pytest.mark.parametrize("path", [
    "/corpus/stats", "/lm/perplexity", "/ner/metrics", "/intent/metrics", "/retrieval/metrics",
    "/evaluation/summary",
])
def test_endpoints_with_only_optional_fields_accept_no_body(path):
    r = client.post(P + path)
    assert r.status_code == 200, r.text
    assert r.json()["mock"] is True


def test_always_real_endpoints_report_mock_false():
    assert client.get(f"{P}/mandi/options").json()["mock"] is False
    assert client.post(f"{P}/ner/annotations").json()["mock"] is False


@pytest.mark.parametrize("path,field", [
    ("/chat", "message"), ("/schemes/search", "query"), ("/summarize", "text"), ("/ner/predict", "text"),
    ("/lm/score", "text"), ("/embeddings/neighbors", "word"), ("/mandi/price", "crop"),
])
@pytest.mark.parametrize("value", ["​‍", "‮", "।।", "\x00\x07"])
def test_text_without_letters_or_digits_is_rejected_before_any_model_runs(path, field, value):
    r = client.post(P + path, json={field: value})
    assert r.status_code == 422, r.text
    assert r.json()["detail"][0]["loc"] == ["body", field]


def test_chat_history_and_session_id_are_validated():
    ok = client.post(f"{P}/chat", json={"message": "नमस्ते", "session_id": "a1b2c3d4e5f6"})
    assert ok.status_code == 200 and ok.json()["session_id"] == "a1b2c3d4e5f6"
    assert client.post(f"{P}/chat", json={"message": "नमस्ते", "session_id": "<script>"}).status_code == 422
    bad_turn = {"message": "नमस्ते", "history": [{"role": "user", "content": "​"}]}
    assert client.post(f"{P}/chat", json=bad_turn).status_code == 422
    too_long = {"message": "नमस्ते", "history": [{"role": "user", "content": "हां"}] * 21}
    assert client.post(f"{P}/chat", json=too_long).status_code == 422


def test_warm_up_is_skipped_in_mock_mode_and_never_raises(monkeypatch, caplog):
    with caplog.at_level(logging.INFO, logger="kisan.api"):
        warm_models()
    assert "mock mode" in caplog.text

    from app.nlp import chat as real_chat
    from app.nlp import lm as real_lm

    monkeypatch.setenv("USE_MOCK_CHAT", "false")
    monkeypatch.setenv("USE_MOCK_LM", "false")
    get_settings.cache_clear()
    monkeypatch.setattr(real_chat, "reply", lambda req: (_ for _ in ()).throw(RuntimeError("no models")))
    monkeypatch.setattr(real_lm, "perplexity", lambda req: None)
    try:
        with caplog.at_level(logging.INFO, logger="kisan.api"):
            warm_models()  # must log, not raise
        assert "Warm-up of chat failed" in caplog.text
        assert "Warm-up of lm done" in caplog.text  # a failed step does not stop the next one
        assert "Warm-up of embeddings skipped" in caplog.text
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
