import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.nlp import schemes
from app.schemas.schemes import SchemesSearchRequest

client = TestClient(app)


@pytest.fixture
def real_schemes(monkeypatch):
    monkeypatch.setenv("USE_MOCK_SCHEMES", "false")
    get_settings.cache_clear()
    try:
        yield
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def _top(query, **kwargs):
    results = schemes.search(SchemesSearchRequest(query=query, **kwargs)).results
    return results[0].id if results else None


@pytest.mark.parametrize("query,expected", [
    ("फसल बीमा", "PMFBY"),
    ("पीएम किसान की किस्त कब आएगी", "PMKISAN"),
    ("pm kisan registration", "PMKISAN"),
    ("किसान क्रेडिट कार्ड कैसे बनवाएं", "KCC"),
    ("सोलर पंप पर सब्सिडी", "PMKUSUM"),
    ("ड्रिप सिंचाई अनुदान", "PMKSY"),
    ("ट्रैक्टर खरीदने पर सब्सिडी", "SMAM"),
    ("जैविक खेती पर सहायता", "PKVY"),
])
def test_scheme_queries_find_the_right_scheme(query, expected):
    assert _top(query) == expected


def test_off_topic_query_returns_nothing_rather_than_a_weak_guess():
    assert _top("क्रिकेट मैच का स्कोर") is None


def test_every_scheme_has_the_fields_the_ui_and_chat_need():
    for scheme in schemes.search(SchemesSearchRequest(query="योजना अनुदान किसान ऋण बीमा", top_k=10)).results:
        assert scheme.eligibility_hi and scheme.documents_hi and scheme.how_to_apply_hi and scheme.benefit_hi


def test_official_links_are_https_or_absent():
    records, _ = schemes._index()
    assert len(records) >= 9
    for record in records:
        assert record["url"] is None or record["url"].startswith("https://")


def test_category_filter_and_top_k():
    assert _top("ड्रिप सिंचाई अनुदान") == "PMKSY"
    assert _top("ड्रिप सिंचाई अनुदान", category="energy") == "PMKUSUM"  # the filter beats the better global match
    assert len(schemes.search(SchemesSearchRequest(query="अनुदान", top_k=2)).results) <= 2


def test_endpoint_in_real_mode(real_schemes):
    body = client.post("/api/v1/schemes/search", json={"query": "फसल बीमा"}).json()
    assert body["mock"] is False and body["results"][0]["id"] == "PMFBY"
