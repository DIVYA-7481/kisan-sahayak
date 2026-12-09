"""SERVE_FRONTEND=true: one process serves the dashboard and the API on the same origin."""
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app

P = "/api/v1"


@pytest.fixture
def spa(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><div id=\"root\"></div>", encoding="utf-8")
    (dist / "assets" / "app-123.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    monkeypatch.setenv("SERVE_FRONTEND", "true")
    monkeypatch.setenv("FRONTEND_DIST", str(dist))
    get_settings.cache_clear()
    try:
        yield TestClient(create_app())
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_root_and_client_routes_serve_index_html(spa):
    for path in ("/", "/chat", "/services?tab=mandi", "/evaluation/deep/link"):
        r = spa.get(path)
        assert r.status_code == 200 and 'id="root"' in r.text, path
        assert r.headers["cache-control"] == "no-cache"


def test_static_files_are_served_with_long_cache(spa):
    r = spa.get("/assets/app-123.js")
    assert r.status_code == 200 and "console.log" in r.text
    assert "immutable" in r.headers["cache-control"]
    assert spa.get("/favicon.svg").status_code == 200


def test_api_docs_and_api_errors_are_untouched(spa):
    assert spa.get(f"{P}/health").json()["status"] == "ok"
    assert spa.post(f"{P}/intent/predict", json={"text": "गेहूं का भाव"}).json()["mock"] is True
    assert spa.get("/openapi.json").status_code == 200
    assert "swagger" in spa.get("/docs").text.lower()
    for method in ("get", "post"):
        r = getattr(spa, method)(f"{P}/does-not-exist")
        assert r.status_code == 404 and r.json()["detail"]["code"] == "NOT_FOUND", method


def test_missing_build_falls_back_to_the_api_root(tmp_path, monkeypatch):
    monkeypatch.setenv("SERVE_FRONTEND", "true")
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "nothing"))
    get_settings.cache_clear()
    try:
        r = TestClient(create_app()).get("/")
        assert r.status_code == 200 and r.json()["api"] == "/api/v1"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
