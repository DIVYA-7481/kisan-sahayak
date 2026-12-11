"""Download the last N days of real Agmarknet prices for every supported crop, all states.

The API serves one crop/region per request, so a dashboard lookup for a new region costs a live call
(about 1 s). Prefetching fills ``data/mandi/cache.csv`` (git-ignored) with real history for all states, so
every lookup, trend and the chatbot's price answers work instantly and offline, and the sample CSV is not
needed. Needs ``DATA_GOV_API_KEY`` in ``.env``. Re-run daily to keep it fresh.

    python -m scripts.mandi              # last 14 days, all 9 crops (~2 min)
    python -m scripts.mandi --days 30
"""
from __future__ import annotations

import argparse
import datetime as dt
import time
from typing import Iterable, Optional

import httpx

from app.config import get_settings
from app.nlp import mandi


def fetch_crop(commodity: str, days: int, delay: float, retries: int = 5) -> list[dict]:
    """Newest-first pages for one commodity until the rows are older than ``days`` from the newest date."""
    settings = get_settings()
    url = mandi.API_URL.format(resource_id=settings.mandi_resource_id)
    rows: list[dict] = []
    offset, newest = 0, None
    while True:
        params = {"api-key": settings.data_gov_api_key, "format": "json", "limit": mandi.RECORD_LIMIT,
                  "offset": offset, "filters[Commodity]": commodity, "sort[Arrival_Date]": "desc"}
        for attempt in range(retries + 1):
            try:
                response = httpx.get(url, params=params, headers=mandi.HTTP_HEADERS, timeout=60)
                response.raise_for_status()
                records = response.json().get("records") or []
                break
            except (httpx.HTTPError, ValueError) as exc:
                if attempt == retries:
                    raise
                wait = 3 * 2 ** attempt
                print(f"    {type(exc).__name__}; retrying in {wait} s")
                time.sleep(wait)
        page = [row for row in (mandi._parse_row(raw) for raw in records) if row]
        if not page:
            break
        newest = newest or page[0]["arrival_date"]
        cutoff = newest - dt.timedelta(days=days - 1)
        rows.extend(row for row in page if row["arrival_date"] >= cutoff)
        if page[-1]["arrival_date"] < cutoff or len(records) < mandi.RECORD_LIMIT:
            break
        offset += mandi.RECORD_LIMIT
        time.sleep(delay)
    return rows


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=14, help="days of history per crop (default 14)")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between requests (default 1)")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if not get_settings().data_gov_api_key:
        print("DATA_GOV_API_KEY is not set in .env; get a free key at https://data.gov.in/ and retry.")
        return 1
    total = 0
    for hindi, crop in mandi.CROPS.items():
        started = time.perf_counter()
        try:
            rows = fetch_crop(crop["api"][0], args.days, args.delay)
        except (httpx.HTTPError, ValueError) as exc:
            print(f"  {crop['en']:9s} failed: {type(exc).__name__}; keeping what is cached")
            continue
        if rows:
            mandi._save_cache(rows)
        states = len({row["state"] for row in rows})
        markets = len({(row["state"], row["market"]) for row in rows})
        dates = sorted({row["arrival_date"] for row in rows})
        span = f"{dates[0]:%d-%m} to {dates[-1]:%d-%m}" if dates else "no rows"
        print(f"  {crop['en']:9s} {len(rows):6d} rows, {markets:4d} markets in {states:2d} states, {span} "
              f"({time.perf_counter() - started:.1f} s)")
        total += len(rows)
        time.sleep(args.delay)
    print(f"Saved {total} rows to {mandi.cache_path()}")
    return 0 if total else 1


if __name__ == "__main__":
    raise SystemExit(main())
