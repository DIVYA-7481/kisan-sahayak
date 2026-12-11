"""Fetch Hindi Wikipedia agriculture articles as plain text for the language-model corpus.

The tracked sample corpus (``data/samples``) has about 700 tokens, which is too small for
the n-gram/LSTM language models and the word embeddings. This script downloads plain-text
extracts of Hindi Wikipedia articles about crops, pests, soil and farming into
``data/raw-input/wikipedia/`` (git-ignored), one ``.txt`` per article with a sidecar
``.meta.json`` that records the title, URL and licence.

Wikipedia text is CC BY-SA 4.0: keep the URLs if you redistribute anything built from it.

Standard library only::

    python -m scripts.corpus.fetch_wikipedia                 # default topics
    python -m scripts.corpus.fetch_wikipedia --max-articles 80
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Iterable, Optional

from .paths import ROOT

API = "https://hi.wikipedia.org/w/api.php"
USER_AGENT = "kisan-sahayak-corpus/1.0 (educational NLP project)"
DEFAULT_OUT = ROOT / "data" / "raw-input" / "wikipedia"

# Search terms: crops, pests/diseases, soil/inputs, farming practice, schemes and markets.
DEFAULT_TOPICS = [
    "कृषि", "खेती", "फसल", "गेहूँ", "धान", "चावल", "मक्का", "बाजरा", "ज्वार", "सरसों",
    "टमाटर", "आलू", "प्याज", "कपास", "गन्ना", "चना", "अरहर", "मूंगफली", "सोयाबीन", "दलहन",
    "कीटनाशक", "फफूंदनाशी", "पादप रोग", "झुलसा रोग", "उर्वरक", "जैविक खेती", "सिंचाई",
    "मृदा", "खरीफ", "रबी", "बीज", "हरित क्रांति", "किसान", "मंडी", "न्यूनतम समर्थन मूल्य",
    "प्रधानमंत्री किसान सम्मान निधि", "फसल बीमा", "पशुपालन", "बागवानी", "मौसम",
    "तिलहन", "मसूर", "मूँग", "उड़द", "बैंगन", "मिर्च", "गोभी", "लहसुन", "अदरक", "हल्दी",
    "केला", "आम", "पपीता", "खाद", "कम्पोस्ट", "हल", "टिड्डी", "दीमक", "सूत्रकृमि",
    "खरपतवार", "मधुमक्खी पालन", "मत्स्य पालन", "किसान क्रेडिट कार्ड", "मृदा स्वास्थ्य कार्ड",
    "कृषि विज्ञान केन्द्र", "भारतीय कृषि अनुसंधान परिषद", "वर्षा", "सूखा",
]

# Search hits that are not about farming (homonyms, places, unrelated topics).
EXCLUDE_TITLES = {
    "कपासी बादल", "बीज मंत्र", "सुहागा", "मंडी, हिमाचल प्रदेश", "मंडी जिला", "आलू बुख़ारा",
    "ज्वार-भाटा", "सांभर", "कीटनाशक प्रतिरोधी मच्छर", "भारत के केंद्रीय अन्तरिम बजट २०१९",
}

# Everything from these headings on is references/links, not prose.
_TAIL_HEADINGS = ("सन्दर्भ", "संदर्भ", "बाहरी कड़ियाँ", "बाहरी कड़ियां", "इन्हें भी देखें", "टिप्पणी", "सन्दर्भ ग्रन्थ")
_HEADING = re.compile(r"^\s*=+\s*(.*?)\s*=+\s*$")
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def _get(params: dict, timeout: float = 30.0, retries: int = 6) -> dict:
    """GET the API, backing off on HTTP 429/503 (Wikipedia rate limits bursts)."""
    query = urllib.parse.urlencode({**params, "format": "json", "formatversion": "2", "maxlag": 5})
    request = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": USER_AGENT})
    wait = 5.0
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 503) or attempt == retries:
                raise
            retry_after = exc.headers.get("Retry-After")
            pause = float(retry_after) if retry_after and retry_after.isdigit() else wait
            print(f"  rate limited (HTTP {exc.code}); waiting {pause:.0f} s")
            time.sleep(pause)
            wait = min(wait * 2, 120.0)
    raise RuntimeError("unreachable")


def search_titles(term: str, limit: int) -> list[tuple[int, str]]:
    data = _get({"action": "query", "list": "search", "srsearch": term, "srnamespace": 0, "srlimit": limit})
    return [(hit["pageid"], hit["title"]) for hit in data.get("query", {}).get("search", [])]


def fetch_extract(pageid: int) -> Optional[str]:
    data = _get({"action": "query", "prop": "extracts", "explaintext": 1, "pageids": pageid})
    pages = data.get("query", {}).get("pages", [])
    return pages[0].get("extract") if pages else None


def clean_extract(text: str, max_chars: int) -> str:
    """Drop headings, reference sections and lines without Devanagari; cap the length."""
    kept: list[str] = []
    for line in text.splitlines():
        heading = _HEADING.match(line)
        if heading:
            if heading.group(1).strip() in _TAIL_HEADINGS:
                break
            continue
        line = line.strip()
        if len(line) < 20 or len(_DEVANAGARI.findall(line)) < len(line) * 0.5:
            continue
        kept.append(line)
    out = "\n".join(kept)
    if len(out) > max_chars:
        cut = out.rfind("।", 0, max_chars)
        out = out[: cut + 1 if cut > 0 else max_chars]
    return out


def fetch(topics: Iterable[str], out_dir: Path, per_topic: int, max_articles: int,
          max_chars: int, min_chars: int, delay: float) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    seen: set[int] = set()
    written = chars = 0
    for existing in out_dir.glob("hiwiki_*.txt"):  # resume: count what is already on disk
        meta_file = existing.with_name(existing.name + ".meta.json")
        title = json.loads(meta_file.read_text(encoding="utf-8")).get("title") if meta_file.exists() else None
        if title in EXCLUDE_TITLES:
            existing.unlink()
            meta_file.unlink()
            continue
        seen.add(int(existing.stem.split("_", 1)[1]))
        written += 1
        chars += len(existing.read_text(encoding="utf-8"))
    for term in topics:
        if written >= max_articles:
            break
        time.sleep(delay)
        try:
            hits = search_titles(term, per_topic)
        except Exception as exc:  # network hiccup: skip the topic, keep going
            print(f"  search failed for {term!r}: {exc}")
            continue
        for pageid, title in hits:
            if written >= max_articles or pageid in seen or title in EXCLUDE_TITLES:
                continue
            seen.add(pageid)
            time.sleep(delay)
            try:
                raw = fetch_extract(pageid)
            except Exception as exc:
                print(f"  fetch failed for {title!r}: {exc}")
                continue
            text = clean_extract(raw or "", max_chars)
            if len(text) < min_chars:
                continue
            path = out_dir / f"hiwiki_{pageid}.txt"
            path.write_text(text + "\n", encoding="utf-8")
            meta = {
                "source": "Wikipedia",
                "title": title,
                "url": "https://hi.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                "licence": "CC BY-SA 4.0",
            }
            path.with_name(path.name + ".meta.json").write_text(
                json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            written += 1
            chars += len(text)
            print(f"  [{written:3d}] {title} ({len(text)} chars)")
    return {"articles": written, "chars": chars, "out_dir": str(out_dir)}


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory")
    parser.add_argument("--topics", nargs="+", default=DEFAULT_TOPICS, help="search terms")
    parser.add_argument("--per-topic", type=int, default=2, help="search hits to try per term (default 2)")
    parser.add_argument("--max-articles", type=int, default=90)
    parser.add_argument("--max-chars", type=int, default=12000, help="cap per article (default 12000)")
    parser.add_argument("--min-chars", type=int, default=400, help="skip shorter articles (default 400)")
    parser.add_argument("--delay", type=float, default=1.5, help="seconds between requests (default 1.5)")
    args = parser.parse_args(list(argv) if argv is not None else None)
    summary = fetch(args.topics, args.out, args.per_topic, args.max_articles,
                    args.max_chars, args.min_chars, args.delay)
    print(f"Wrote {summary['articles']} articles ({summary['chars']} chars) to {summary['out_dir']}")
    return 0 if summary["articles"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
