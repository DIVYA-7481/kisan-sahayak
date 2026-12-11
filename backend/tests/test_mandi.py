import datetime as dt

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.errors import ResourceNotFound
from app.main import app
from app.nlp import mandi
from app.schemas.mandi import MandiPriceRequest

client = TestClient(app)
HEADER = "state,district,market,commodity,variety,arrival_date,min_price,max_price,modal_price\n"
SAMPLE = HEADER + "\n".join([
    "Haryana,Karnal,Karnal,Wheat,Other,2026-11-01,2000,2400,2200",
    "Haryana,Karnal,Karnal,Wheat,Other,2026-11-02,2050,2450,2250",
    "Haryana,Karnal,Karnal,Wheat,Other,2026-11-03,2100,2500,2300",
    "Haryana,Hisar,Hisar,Wheat,Other,2026-11-01,1900,2300,2100",
    "Haryana,Hisar,Hisar,Wheat,Other,2026-11-03,2000,2600,2200",
    "Punjab,Ludhiana,Ludhiana,Wheat,Other,2026-11-03,2200,2700,2400",
    "Haryana,Karnal,Karnal,Tomato,Other,2026-11-03,1500,2500,2000",
]) + "\n"


@pytest.fixture
def mandi_dir(tmp_path, monkeypatch):
    directory = tmp_path / "mandi"
    directory.mkdir()
    (directory / "sample_prices.csv").write_text(SAMPLE, encoding="utf-8")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("USE_MOCK_MANDI", "false")
    monkeypatch.delenv("DATA_GOV_API_KEY", raising=False)
    # Ignore the developer's .env too, or a real key there makes these tests call data.gov.in.
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setattr(mandi, "_live_down_until", 0.0)
    monkeypatch.setattr(mandi, "_last_fetch", {})
    get_settings.cache_clear()
    try:
        yield directory
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def _live_rows(day: str, modal: int):
    raw = {"state": "Haryana", "district": "Karnal", "market": "Karnal", "commodity": "Wheat", "variety": "Dara",
           "arrival_date": day, "min_price": str(modal - 200), "max_price": str(modal + 200), "modal_price": str(modal)}
    return [mandi._parse_row(raw)]


def test_parse_row_handles_api_date_format_odd_keys_and_missing_prices():
    row = mandi._parse_row({"State": "Haryana", "District": "Karnal", "Market": "Karnal", "Commodity": "Wheat",
                            "Variety": "Dara", "Arrival_Date": "03/11/2026", "Min_x0020_Price": "2,000",
                            "Max_x0020_Price": "2400", "Modal_x0020_Price": "2200.0"})
    assert row["arrival_date"] == dt.date(2026, 11, 3)
    assert (row["min_price"], row["max_price"], row["modal_price"]) == (2000, 2400, 2200)
    assert mandi._parse_row({"state": "Haryana", "market": "Karnal", "commodity": "Wheat",
                             "arrival_date": "03/11/2026", "min_price": "NA", "max_price": "NA",
                             "modal_price": "NA"}) is None


def test_sample_fallback_aggregates_markets_per_day(mandi_dir):
    body = mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा", days=7))
    assert body.data_mode == "sample" and not body.mock
    assert body.markets == ["Hisar", "Karnal"]
    assert [p.date.day for p in body.series] == [1, 2, 3]
    first = body.series[0]  # Karnal 2000/2400/2200 and Hisar 1900/2300/2100
    assert (first.min_price, first.max_price, first.modal_price) == (1900, 2400, 2150)
    assert body.state == "हरियाणा" and body.market == "2 मंडियों का औसत"
    assert body.trend == "up" and body.change_pct > 0
    assert "DATA_GOV_API_KEY" in body.note


def test_filters_by_market_district_and_window_anchored_on_newest_data(mandi_dir):
    one = mandi.price(MandiPriceRequest(crop="wheat", market="karnal", state="Haryana", days=2))
    assert one.market == "Karnal" and [p.date.day for p in one.series] == [2, 3]
    assert mandi.price(MandiPriceRequest(crop="गेहूं", district="Hisar", days=30)).markets == ["Hisar"]


def test_unknown_crop_is_not_found(mandi_dir):
    with pytest.raises(ResourceNotFound):
        mandi.price(MandiPriceRequest(crop="xyzzy"))


def test_region_without_data_widens_instead_of_failing(mandi_dir):
    # State with no rows -> all markets, and the note says the state filter was dropped.
    kerala = mandi.price(MandiPriceRequest(crop="गेहूं", state="केरल"))
    assert kerala.markets == ["Hisar", "Karnal", "Ludhiana"] and kerala.state == "कई राज्य"
    assert "state 'केरल'" in kerala.note and "all available markets" in kerala.note
    # Unknown district inside a known state -> that state's markets.
    sirsa = mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा", district="Sirsa"))
    assert sirsa.markets == ["Hisar", "Karnal"] and "district 'Sirsa'" in sirsa.note and "state" not in sirsa.note
    # Misspelt market inside a known district -> that district only.
    typo = mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा", district="Karnal", market="Xyz"))
    assert typo.markets == ["Karnal"] and "market 'Xyz'" in typo.note and "district 'Karnal' instead" in typo.note
    # Crop missing from the region entirely still answers from wherever it is traded.
    tomato = mandi.price(MandiPriceRequest(crop="टमाटर", state="पंजाब"))
    assert tomato.markets == ["Karnal"]
    # Exact matches carry no widening note.
    assert "No prices found" not in mandi.price(MandiPriceRequest(crop="गेहूं", state="पंजाब")).note


def test_live_fetch_is_cached_and_builds_history(mandi_dir, monkeypatch):
    monkeypatch.setenv("DATA_GOV_API_KEY", "test-key")
    get_settings.cache_clear()
    calls = []
    monkeypatch.setattr(mandi, "_fetch_live", lambda c, s, d: calls.append((c, s, d)) or _live_rows("05/12/2026", 2600))

    first = mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा", days=7))
    assert calls == [("Wheat", "Haryana", None)]
    assert first.data_mode == "live" and first.latest.modal_price == 2600
    assert first.trend == "stable" and "Only one day" in first.note
    assert (mandi_dir / "cache.csv").exists()

    # Within the freshness window the same region is served from the cache without another call.
    again = mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा", days=7))
    assert len(calls) == 1 and again.data_mode == "live" and again.latest.modal_price == 2600

    mandi._last_fetch.clear()  # window over
    monkeypatch.setattr(mandi, "_fetch_live", lambda c, s, d: _live_rows("06/12/2026", 2700))
    second = mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा", days=7))
    assert [p.modal_price for p in second.series] == [2600, 2700]  # yesterday's fetch is now history

    mandi._last_fetch.clear()
    monkeypatch.setattr(mandi, "_fetch_live", lambda c, s, d: _live_rows("06/12/2026", 2750))
    third = mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा", days=7))
    assert [p.modal_price for p in third.series] == [2600, 2750]  # same day re-fetched: overwritten, not duplicated


def test_failed_live_call_falls_back_with_a_note_and_never_raises(mandi_dir, monkeypatch):
    monkeypatch.setenv("DATA_GOV_API_KEY", "test-key")
    get_settings.cache_clear()

    def boom(*args):
        raise httpx.ConnectTimeout("slow")

    monkeypatch.setattr(mandi, "_fetch_live", boom)
    body = mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा"))
    assert body.data_mode == "sample" and "ConnectTimeout" in body.note


def test_failed_live_call_pauses_live_fetches_so_requests_stay_fast(mandi_dir, monkeypatch):
    monkeypatch.setenv("DATA_GOV_API_KEY", "test-key")
    get_settings.cache_clear()
    calls = []

    def slow_then_down(*args):
        calls.append(args)
        raise httpx.ReadTimeout("no answer")

    monkeypatch.setattr(mandi, "_fetch_live", slow_then_down)
    mandi.price(MandiPriceRequest(crop="गेहूं"))
    second = mandi.price(MandiPriceRequest(crop="टमाटर"))
    assert len(calls) == 1  # the second request did not wait for another timeout
    assert second.data_mode == "sample" and "retried later" in second.note

    monkeypatch.setattr(mandi, "_live_down_until", 0.0)  # cool-down over -> live is tried again
    monkeypatch.setattr(mandi, "_fetch_live", lambda c, s, d: _live_rows("05/12/2026", 2600))
    assert mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा")).data_mode == "live"


def test_api_key_is_sent_as_a_query_parameter_not_stored(mandi_dir, monkeypatch):
    monkeypatch.setenv("DATA_GOV_API_KEY", "secret-123")
    get_settings.cache_clear()
    seen = {}

    class Response:
        def raise_for_status(self): ...
        def json(self):
            return {"records": [{"state": "Haryana", "district": "Karnal", "market": "Karnal", "commodity": "Wheat",
                                 "variety": "Dara", "arrival_date": "05/12/2026", "min_price": "1", "max_price": "3",
                                 "modal_price": "2"}]}

    monkeypatch.setattr(mandi.httpx, "get", lambda url, params, headers, timeout:
                        seen.update(url=url, params=params, headers=headers) or Response())
    mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा", district="Karnal"))
    assert seen["params"]["api-key"] == "secret-123"
    assert not seen["headers"]["User-Agent"].startswith("python")  # data.gov.in stalls default client agents
    assert seen["params"]["sort[Arrival_Date]"] == "desc"
    assert seen["params"]["filters[Commodity]"] == "Wheat" and seen["params"]["filters[District]"] == "Karnal"
    assert "secret-123" not in (mandi_dir / "cache.csv").read_text(encoding="utf-8")


def test_endpoints_in_real_mode(mandi_dir):
    ok = client.post("/api/v1/mandi/price", json={"crop": "टमाटर", "state": "हरियाणा"})
    assert ok.status_code == 200 and ok.json()["data_mode"] == "sample"
    assert client.post("/api/v1/mandi/price", json={"crop": "xyzzy"}).status_code == 404
    options = client.get("/api/v1/mandi/options").json()
    assert options["live_enabled"] is False and {"hi": "गेहूं", "en": "wheat"} in options["crops"]


def test_find_state_and_crop_in_free_text():
    assert mandi.find_state("पंजाब में गेहूं का भाव") == "पंजाब"
    assert mandi.find_state("मध्य प्रदेश में प्याज") == "मध्य प्रदेश"
    assert mandi.find_state("आज का भाव") is None
    assert mandi.find_crop("आज Tomato का भाव") == "टमाटर"


def test_fresh_cache_is_served_without_a_live_call_or_warning(mandi_dir, monkeypatch):
    monkeypatch.setenv("DATA_GOV_API_KEY", "test-key")
    get_settings.cache_clear()
    today = dt.date.today()
    mandi._save_cache([{**_live_rows("01/01/2026", 2500)[0], "state": "Odisha", "district": "Cuttack",
                        "market": "Cuttack APMC", "commodity": "Tomato", "arrival_date": today - dt.timedelta(days=d)}
                       for d in (0, 1)])
    calls = []
    monkeypatch.setattr(mandi, "_fetch_live", lambda *args: calls.append(args) or [])
    body = mandi.price(MandiPriceRequest(crop="टमाटर", state="ओडिशा"))
    assert calls == [] and body.data_mode == "cache" and body.note is None
    assert body.markets == ["Cuttack APMC"] and body.latest.date == today
    mandi.price(MandiPriceRequest(crop="गेहूं", state="हरियाणा"))  # wheat is not in the cache -> live is tried
    assert len(calls) == 1


def test_many_markets_use_a_percentile_range_so_one_outlier_does_not_set_it():
    day = dt.date(2026, 12, 10)
    rows = [{"arrival_date": day, "min_price": 2000 + i, "max_price": 2600 + i, "modal_price": 2300} for i in range(20)]
    rows.append({"arrival_date": day, "min_price": 100, "max_price": 9000, "modal_price": 2300})  # one odd market
    point = mandi._daily(rows, 7)[0]
    assert 1900 < point.min_price < 2010 and 2600 < point.max_price < 2700 and point.modal_price == 2300
