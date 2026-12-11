"""Runtime mandi prices: data.gov.in (Agmarknet) with a local CSV fallback.

Order of preference for every request:

1. **live**   - ``DATA_GOV_API_KEY`` is set and the API answered. The rows are merged into
   ``data/mandi/cache.csv`` so the cache grows into a price history.
2. **cache**  - earlier live rows from ``cache.csv`` (used when there is no key or the call failed).
3. **sample** - the illustrative ``data/mandi/sample_prices.csv`` shipped with the repo.

The data.gov.in daily-price resource returns the current day's arrivals, not a time series, so a trend
only appears after the cache has collected several days of live fetches. The response states which tier
served it (``data_mode``) so the UI never presents sample numbers as real prices.
"""
from __future__ import annotations

import csv
import datetime as dt
import statistics
import threading
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Optional

import httpx

from app.config import get_settings
from app.errors import ResourceNotFound
from app.nlp.hindi_text import normalize, tokenize
from app.schemas.common import SourceRef
from app.schemas.mandi import (
    MandiOption,
    MandiOptionsResponse,
    MandiPriceRequest,
    MandiPriceResponse,
    PricePoint,
)

API_URL = "https://api.data.gov.in/resource/{resource_id}"
COLUMNS = ["state", "district", "market", "commodity", "variety", "arrival_date",
           "min_price", "max_price", "modal_price"]
RECORD_LIMIT = 1000  # data.gov.in's maximum page size
# data.gov.in stalls requests that carry Python HTTP clients' default User-Agent (they time out or end in 502).
HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; kisan-sahayak/1.0)"}
# A region already fetched within this window is served from the cache without another live call.
LIVE_FRESH_S = 1800.0
# A crop whose cached prices (e.g. from `python -m scripts.mandi`) are this recent is served from the cache
# without a per-request live call: data.gov.in answers in ~1 s on a good day and times out on a bad one.
CACHE_FRESH_DAYS = 3
ROBUST_RANGE_MIN_MARKETS = 10
_last_fetch: dict[tuple, tuple[float, bool]] = {}  # region -> (when, had rows)
CACHE_KEEP_DAYS = 180
TREND_THRESHOLD_PCT = 1.5
# After a failed live call, skip data.gov.in for this long so every request does not wait for the timeout.
LIVE_COOLDOWN_S = 1800.0
_live_down_until = 0.0

# Hindi name -> (English label, commodity names as Agmarknet spells them, extra spellings).
# The Agmarknet names are exact-match filter values; I have not been able to verify every one against
# the live API from this machine.
CROPS: dict[str, dict[str, Any]] = {
    "गेहूं": {"en": "wheat", "api": ("Wheat",), "aliases": ("गेहूँ", "wheat")},
    # Agmarknet renamed Paddy(Dhan)(Common) to Paddy(Common) in Nov 2025; the old name still matches older cache rows.
    "धान": {"en": "paddy", "api": ("Paddy(Common)", "Paddy(Dhan)(Common)"), "aliases": ("चावल", "paddy", "rice")},
    "मक्का": {"en": "maize", "api": ("Maize",), "aliases": ("मकई", "maize", "corn")},
    "चना": {"en": "chickpea", "api": ("Bengal Gram(Gram)(Whole)",), "aliases": ("gram", "chickpea")},
    "सरसों": {"en": "mustard", "api": ("Mustard",), "aliases": ("सरसो", "mustard")},
    "कपास": {"en": "cotton", "api": ("Cotton",), "aliases": ("cotton",)},
    "टमाटर": {"en": "tomato", "api": ("Tomato",), "aliases": ("tomato",)},
    "आलू": {"en": "potato", "api": ("Potato",), "aliases": ("potato",)},
    "प्याज": {"en": "onion", "api": ("Onion",), "aliases": ("प्याज़", "pyaz", "onion")},
}
STATES: dict[str, str] = {
    "उत्तर प्रदेश": "Uttar Pradesh", "पंजाब": "Punjab", "हरियाणा": "Haryana", "राजस्थान": "Rajasthan",
    "मध्य प्रदेश": "Madhya Pradesh", "महाराष्ट्र": "Maharashtra", "गुजरात": "Gujarat", "बिहार": "Bihar",
    "पश्चिम बंगाल": "West Bengal", "कर्नाटक": "Karnataka", "आंध्र प्रदेश": "Andhra Pradesh",
    "तेलंगाना": "Telangana", "तमिलनाडु": "Tamil Nadu", "ओडिशा": "Odisha", "छत्तीसगढ़": "Chattisgarh",
    "झारखंड": "Jharkhand", "उत्तराखंड": "Uttarakhand", "हिमाचल प्रदेश": "Himachal Pradesh",
    "दिल्ली": "NCT of Delhi", "केरल": "Kerala", "असम": "Assam",
}
_ADVISORY = {
    "up": "भाव में तेजी है। भंडारण की सुविधा हो तो बिक्री से पहले दो-तीन दिन भाव पर नज़र रखें।",
    "down": "भाव में गिरावट है। जल्दबाजी में बिक्री से बचें और नजदीकी अन्य मंडियों के भाव भी देखें।",
    "stable": "भाव लगभग स्थिर हैं। बिक्री से पहले अपनी नजदीकी मंडी में भाव की पुष्टि कर लें।",
}

_ALIASES = {normalize(a).casefold(): hi for hi, c in CROPS.items() for a in (hi, *c["aliases"])}
_STATE_HI = {en.casefold(): hi for hi, en in STATES.items()}
_STATE_EN = {normalize(hi): en for hi, en in STATES.items()}
_CACHE_LOCK = threading.Lock()


def mandi_dir() -> Path:
    return get_settings().data_dir / "mandi"


def sample_path() -> Path:
    return mandi_dir() / "sample_prices.csv"


def cache_path() -> Path:
    return mandi_dir() / "cache.csv"


def resolve_crop(name: str) -> Optional[str]:
    return _ALIASES.get(normalize(name).casefold())


def find_crop(text: str) -> Optional[str]:
    """First priced crop mentioned in free text. Cheaper and more reliable than the CRF for this one job."""
    return next((crop for token in tokenize(text) if (crop := resolve_crop(token))), None)


def english_state(name: str) -> str:
    """Hindi or English state name -> the spelling the API filters on (unknown names pass through)."""
    cleaned = normalize(name)
    return _STATE_EN.get(cleaned) or next(
        (en for en in STATES.values() if en.casefold() == cleaned.casefold()), cleaned)


def find_state(text: str) -> Optional[str]:
    """First Hindi state name mentioned in free text (used by the chatbot)."""
    cleaned = normalize(text)
    for hi in sorted(STATES, key=len, reverse=True):
        if hi in cleaned:
            return hi
    return None


def options() -> MandiOptionsResponse:
    return MandiOptionsResponse(
        crops=[MandiOption(hi=hi, en=c["en"]) for hi, c in CROPS.items()],
        states=[MandiOption(hi=hi, en=en) for hi, en in STATES.items()],
        live_enabled=bool(get_settings().data_gov_api_key),
    )


# --- rows ----------------------------------------------------------------------------------------

def _parse_date(value: str) -> Optional[dt.date]:
    for pattern in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(value.strip(), pattern).date()
        except ValueError:
            continue
    return None


def _parse_row(raw: dict[str, Any]) -> Optional[dict[str, Any]]:
    # Some data.gov.in resources spell keys "Modal_x0020_Price"; fold both spellings together.
    row = {str(k).lower().replace("_x0020_", "_"): v for k, v in raw.items()}
    date = _parse_date(str(row.get("arrival_date", "")))
    try:
        prices = [int(float(str(row[k]).replace(",", ""))) for k in ("min_price", "max_price", "modal_price")]
    except (KeyError, ValueError):  # the API reports missing prices as "NA"
        return None
    if date is None or not row.get("commodity") or not row.get("market"):
        return None
    # Agmarknet has a few placeholder rows (0/0/0) and swapped values; they would show as "₹0" minimums.
    if min(prices) <= 0 or not prices[0] <= prices[2] <= prices[1]:
        return None
    return {
        "state": str(row.get("state", "")).strip(), "district": str(row.get("district", "")).strip(),
        "market": str(row["market"]).strip(), "commodity": str(row["commodity"]).strip(),
        "variety": str(row.get("variety", "")).strip(), "arrival_date": date,
        "min_price": prices[0], "max_price": prices[1], "modal_price": prices[2],
    }


def _read_csv(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = (_parse_row(raw) for raw in csv.DictReader(handle))
        return [row for row in rows if row]


@lru_cache(maxsize=4)
def _load(path_str: str, mtime_ns: int, size: int) -> tuple[dict[str, Any], ...]:
    return tuple(_read_csv(Path(path_str)))


def _rows(path: Path) -> tuple[dict[str, Any], ...]:
    if not path.exists():
        return ()
    stat = path.stat()  # size joins mtime in the key: two writes inside one clock tick must not look identical
    return _load(str(path), stat.st_mtime_ns, stat.st_size)


@lru_cache(maxsize=4)
def _newest_by_commodity(path_str: str, mtime_ns: int, size: int) -> dict[str, dt.date]:
    newest: dict[str, dt.date] = {}
    for row in _load(path_str, mtime_ns, size):
        key = row["commodity"].casefold()
        if key not in newest or row["arrival_date"] > newest[key]:
            newest[key] = row["arrival_date"]
    return newest


def _cache_is_fresh(crop: str) -> bool:
    path = cache_path()
    if not path.exists():
        return False
    stat = path.stat()
    newest = _newest_by_commodity(str(path), stat.st_mtime_ns, stat.st_size)
    dates = [newest[name.casefold()] for name in CROPS[crop]["api"] if name.casefold() in newest]
    return bool(dates) and max(dates) >= dt.date.today() - dt.timedelta(days=CACHE_FRESH_DAYS)


def _row_key(row: dict[str, Any]) -> tuple:
    return (row["state"], row["district"], row["market"], row["commodity"], row["variety"], row["arrival_date"])


def _save_cache(new_rows: Iterable[dict[str, Any]]) -> None:
    path = cache_path()
    with _CACHE_LOCK:
        merged = {_row_key(r): r for r in _read_csv(path)}
        merged.update({_row_key(r): r for r in new_rows})  # a re-fetched day overwrites its earlier value
        newest = max(r["arrival_date"] for r in merged.values())
        keep = [r for r in merged.values() if (newest - r["arrival_date"]).days <= CACHE_KEEP_DAYS]
        path.parent.mkdir(parents=True, exist_ok=True)
        # Write-then-replace so a crash mid-write cannot leave a truncated cache that hides real history.
        temp = path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            for row in sorted(keep, key=_row_key):
                writer.writerow({**row, "arrival_date": row["arrival_date"].isoformat()})
        temp.replace(path)
        # mtime and size can both be unchanged by a same-day price correction, so the read cache cannot be trusted.
        _load.cache_clear()
        _newest_by_commodity.cache_clear()


def _fetch_live(commodity: str, state: Optional[str], district: Optional[str]) -> list[dict[str, Any]]:
    settings = get_settings()
    params: dict[str, Any] = {
        "api-key": settings.data_gov_api_key, "format": "json", "limit": RECORD_LIMIT,
        # Field names are case-sensitive in this resource: a lowercase sort key returns no records at all.
        "filters[Commodity]": commodity, "sort[Arrival_Date]": "desc",  # newest days first
    }
    if state:
        params["filters[State]"] = state
    if district:
        params["filters[District]"] = district
    response = httpx.get(API_URL.format(resource_id=settings.mandi_resource_id), params=params,
                         headers=HTTP_HEADERS, timeout=settings.mandi_timeout_s)
    response.raise_for_status()
    rows = (_parse_row(raw) for raw in response.json().get("records") or [])
    return [row for row in rows if row]


# --- selection and aggregation -------------------------------------------------------------------

def _matches(row: dict[str, Any], crop: str, state: Optional[str], district: Optional[str],
             market: Optional[str]) -> bool:
    if row["commodity"].casefold() not in {name.casefold() for name in CROPS[crop]["api"]}:
        return False
    if state and row["state"].casefold() != state.casefold():
        return False
    if district and row["district"].casefold() != district.casefold():
        return False
    return not market or market.casefold() in row["market"].casefold()


def _daily(rows: list[dict[str, Any]], days: int) -> list[PricePoint]:
    latest = max(r["arrival_date"] for r in rows)
    cutoff = latest - dt.timedelta(days=days - 1)  # anchored on the newest data, not on today's date
    by_date: dict[dt.date, list[dict[str, Any]]] = {}
    for row in rows:
        if row["arrival_date"] >= cutoff:
            by_date.setdefault(row["arrival_date"], []).append(row)
    # Across markets: the lowest min, the highest max and the average modal price of that day. With many
    # markets (an all-India view has ~800) one outlier market would set the range, so use the 10th/90th
    # percentile of the markets' min/max prices instead.
    def low(day: list[dict[str, Any]]) -> int:
        values = sorted(r["min_price"] for r in day)
        return values[0] if len(values) < ROBUST_RANGE_MIN_MARKETS else round(statistics.quantiles(values, n=10)[0])

    def high(day: list[dict[str, Any]]) -> int:
        values = sorted(r["max_price"] for r in day)
        return values[-1] if len(values) < ROBUST_RANGE_MIN_MARKETS else round(statistics.quantiles(values, n=10)[-1])

    return [
        PricePoint(date=date, min_price=low(day), max_price=high(day),
                   modal_price=round(statistics.fmean(r["modal_price"] for r in day)))
        for date, day in sorted(by_date.items())
    ]


def _mark_live_down() -> None:
    global _live_down_until
    _live_down_until = time.monotonic() + LIVE_COOLDOWN_S


Scope = tuple[Optional[str], Optional[str], Optional[str]]


def _scopes(state: Optional[str], district: Optional[str], market: Optional[str]) -> list[Scope]:
    """(state, district, market) filters from exact to all-India, without duplicates."""
    scopes: list[Scope] = []
    for scope in ((state, district, market), (state, district, None), (state, None, None), (None, None, None)):
        if scope not in scopes:
            scopes.append(scope)
    return scopes


def _widened_note(req: MandiPriceRequest, scope: Scope) -> str:
    requested = (("state", req.state, scope[0]), ("district", req.district, scope[1]), ("market", req.market, scope[2]))
    dropped = ", ".join(f"{label} '{value}'" for label, value, kept in requested if value and not kept)
    shown = (f"all markets in district '{req.district}'" if scope[1] else f"all markets in '{req.state}'" if scope[0]
             else "the average of all available markets")
    return f"No prices found for {dropped}; showing {shown} instead."


def _one_or(values: set[str], fallback: Optional[str]) -> Optional[str]:
    return next(iter(values)) if len(values) == 1 else fallback


def price(req: MandiPriceRequest) -> MandiPriceResponse:
    crop = resolve_crop(req.crop)
    if crop is None:
        raise ResourceNotFound(
            f"Crop '{req.crop}' has no mandi price mapping. Available: {', '.join(CROPS)}", code="MANDI_CROP_UNKNOWN"
        )
    state = english_state(req.state) if req.state else None
    district = normalize(req.district) if req.district else None
    market = normalize(req.market) if req.market else None

    settings, note, live = get_settings(), None, False
    region = (crop, state, district)
    no_records = "data.gov.in returned no records for this crop and region."
    if not settings.data_gov_api_key:
        note = "DATA_GOV_API_KEY is not set, so live prices were not requested."
    elif _cache_is_fresh(crop):
        pass  # recent real prices are already cached for every state
    elif time.monotonic() < _live_down_until:
        note = "data.gov.in did not respond a few minutes ago, so saved data is shown; live prices are retried later."
    elif region in _last_fetch and time.monotonic() - _last_fetch[region][0] < LIVE_FRESH_S:
        live = _last_fetch[region][1]  # fetched within the last half hour: the cache already holds those rows
        note = None if live else no_records
    else:
        try:
            fetched = _fetch_live(CROPS[crop]["api"][0], state, district)
            if fetched:
                _save_cache(fetched)
                live = True
            else:
                note = no_records
            _last_fetch[region] = (time.monotonic(), live)
        except (httpx.HTTPError, ValueError) as exc:
            _mark_live_down()
            note = f"Live fetch failed ({type(exc).__name__}); used saved data instead."

    # Real (live/cached) rows first at every scope; the sample CSV only if the cache has nothing for this crop.
    # Within a source: exact filters, then drop market, district and state, and say which filters were dropped.
    rows, mode, widened = [], "sample", None
    for source, source_mode in ((_rows(cache_path()), "live" if live else "cache"), (_rows(sample_path()), "sample")):
        for scope in _scopes(state, district, market):
            rows = [r for r in source if _matches(r, crop, *scope)]
            if rows:
                mode = source_mode
                widened = _widened_note(req, scope) if scope != (state, district, market) else None
                break
        if rows:
            break
    if not rows:
        raise ResourceNotFound(f"No price data for '{req.crop}' yet.", code="MANDI_NO_DATA")
    if mode == "cache" or (widened and note == no_records):
        note = None  # real saved prices: a failed or empty refresh is not worth a warning
    if mode == "sample" and not widened:
        note = note or "No cached rows matched this crop and region; showing the sample CSV."
    note = " ".join(part for part in (widened, note) if part) or None

    series = _daily(rows, req.days)
    first, last = series[0].modal_price, series[-1].modal_price
    change = round((last - first) / first * 100, 2) if len(series) > 1 and first else 0.0
    trend = "up" if change > TREND_THRESHOLD_PCT else "down" if change < -TREND_THRESHOLD_PCT else "stable"
    if len(series) < 2 and mode != "sample":
        note = note or "Only one day of prices is saved so far, so there is no trend yet."

    markets = sorted({r["market"] for r in rows if r["arrival_date"] >= series[0].date})
    state_en = _one_or({r["state"] for r in rows}, None)
    source_name = {"live": "Agmarknet / data.gov.in", "cache": "Agmarknet / data.gov.in (सहेजा हुआ डेटा)",
                   "sample": "नमूना डेटा (उदाहरण, असली भाव नहीं)"}[mode]
    return MandiPriceResponse(
        crop=CROPS[crop]["en"], crop_hi=crop,
        market=markets[0] if len(markets) == 1 else f"{len(markets)} मंडियों का औसत",
        state=_STATE_HI.get((state_en or "").casefold(), state_en) or "कई राज्य",
        district=_one_or({r["district"] for r in rows}, None),
        latest=series[-1], series=series, trend=trend, change_pct=change, advisory_hi=_ADVISORY[trend],
        source=SourceRef(name=source_name, title="Current daily price of various commodities (mandi)",
                         url="https://agmarknet.gov.in/"),
        data_mode=mode, markets=markets, note=note, mock=False,
    )
