"""Real corpus statistics served from ``data/cleaned/stats.json``.

The pipeline writes one compact ``documents`` entry per cleaned document so the
API can apply category/source filters without re-reading the full corpus. The
same aggregation code also powers ``/corpus/analyze`` for an uploaded text file,
so both endpoints expose identical statistics.
"""
from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

from fastapi import HTTPException

from app.config import get_settings
from app.nlp.hindi_text import (
    HINDI_STOPWORDS,
    is_word_token,
    normalize,
    split_sentences,
    tokenize,
)
from app.nlp.lexicons import UNIT_TERMS, chemical_counts, lexicon_counts
from app.schemas.corpus import (
    CorpusAnalyzeRequest,
    CorpusStatsRequest,
    CorpusStatsResponse,
    CoveragePoint,
    FreqItem,
    LengthBin,
    LengthSummary,
    ScriptShare,
    WordFrequencyItem,
    ZipfPoint,
)

# Keep these bins aligned with scripts/corpus/stats.py.
_DOC_BINS = ((0, 50), (51, 100), (101, 200), (201, 300), (301, 500), (501, 1000), (1001, None))
_SENTENCE_BINS = ((1, 5), (6, 10), (11, 15), (16, 20), (21, 30), (31, 40), (41, 50), (51, None))
_WORD_BINS = ((1, 2), (3, 4), (5, 6), (7, 8), (9, 10), (11, None))
_COVERAGE_TARGETS = (0.10, 0.25, 0.50, 0.90, 0.95)
_ZIPF_RANKS = (1, 2, 3, 4, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987,
               1597, 2584, 4181, 6765, 10946)
_MAX_UPLOAD_BYTES = 2 * 1024 * 1024
_UPLOAD_EXTENSIONS = {".txt", ".md"}


def _stats_path() -> Path:
    return get_settings().data_dir / "cleaned" / "stats.json"


def _missing_stats(path: Path) -> HTTPException:
    return HTTPException(
        status_code=503,
        detail={
            "code": "CORPUS_NOT_BUILT",
            "message": (
                "Corpus statistics are not available. Run "
                "`python -m scripts.corpus build` from the repository root."
            ),
            "path": str(path),
        },
    )


def _upload_error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


@lru_cache(maxsize=4)
def _read_stats(path_str: str, mtime_ns: int, size: int) -> dict:
    with Path(path_str).open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def _load_stats() -> dict:
    path = _stats_path()
    try:
        stat = path.stat()
    except FileNotFoundError:
        raise _missing_stats(path) from None
    except OSError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "CORPUS_STATS_INVALID",
                "message": f"Could not stat corpus statistics: {exc}",
                "path": str(path),
            },
        ) from exc
    try:
        payload = _read_stats(str(path), stat.st_mtime_ns, stat.st_size)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "CORPUS_STATS_INVALID",
                "message": f"Could not read corpus statistics: {exc}",
                "path": str(path),
            },
        ) from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("documents"), list):
        raise HTTPException(
            status_code=503,
            detail={
                "code": "CORPUS_STATS_INCOMPLETE",
                "message": (
                    "stats.json has no `documents` section. Re-run "
                    "`python -m scripts.corpus build` with the current pipeline."
                ),
                "path": str(path),
            },
        )
    return payload


def _doc_sentences(doc: dict) -> list[list[str]]:
    sentences = doc.get("sentences")
    if not isinstance(sentences, list):
        return []
    result = []
    for sentence in sentences:
        if not isinstance(sentence, list):
            continue
        tokens = [str(token) for token in sentence if is_word_token(str(token))]
        if tokens:
            result.append(tokens)
    return result


def _doc_tokens(doc: dict) -> list[str]:
    return [token for sentence in _doc_sentences(doc) for token in sentence]


def _filter_docs(payload: dict, req: CorpusStatsRequest) -> list[dict]:
    docs = [doc for doc in payload.get("documents", []) if isinstance(doc, dict)]
    if req.category:
        docs = [doc for doc in docs if doc.get("category") == req.category]
    if req.source:
        docs = [doc for doc in docs if doc.get("source") == req.source]
    return docs


def _histogram(
    values: Iterable[int], bins: tuple[tuple[int, Optional[int]], ...]
) -> list[LengthBin]:
    values = list(values)
    total = len(values)
    result = []
    for lower, upper in bins:
        if upper is None:
            count = sum(1 for value in values if value >= lower)
        else:
            count = sum(1 for value in values if lower <= value <= upper)
        result.append(
            LengthBin(
                lower=lower,
                upper=upper,
                count=count,
                share=round(count / total, 4) if total else 0.0,
            )
        )
    return result


def _summary(values: Sequence[int]) -> Optional[LengthSummary]:
    if not values:
        return None
    ordered = sorted(values)
    p90_index = max(0, min(len(ordered) - 1, int(len(ordered) * 0.9) - 1))
    return LengthSummary(
        mean=round(sum(ordered) / len(ordered), 1),
        median=round(float(statistics.median(ordered)), 1),
        p90=ordered[p90_index],
        min=ordered[0],
        max=ordered[-1],
    )


def _coverage_curve(freq: Counter) -> list[CoveragePoint]:
    total = sum(freq.values())
    ranked = freq.most_common()
    cumulative = 0
    types = 0
    curve = []
    for target in _COVERAGE_TARGETS:
        threshold = total * target
        while types < len(ranked) and cumulative < threshold:
            cumulative += ranked[types][1]
            types += 1
        curve.append(
            CoveragePoint(
                target=target,
                types=types,
                tokens=cumulative,
                share=round(cumulative / total, 4) if total else 0.0,
            )
        )
    return curve


def _script_share(tokens: Iterable[str]) -> ScriptShare:
    devanagari = latin = numeric = 0
    for token in tokens:
        for char in token:
            if "\u0900" <= char <= "\u097f":
                devanagari += 1
            elif char.isascii() and char.isalpha():
                latin += 1
            elif char.isdigit():
                numeric += 1
    total = devanagari + latin + numeric
    if not total:
        return ScriptShare(devanagari=0.0, latin=0.0, numeric=0.0)
    return ScriptShare(
        devanagari=round(devanagari / total, 4),
        latin=round(latin / total, 4),
        numeric=round(numeric / total, 4),
    )


def _token_script_share(tokens: Iterable[str]) -> ScriptShare:
    """Classify each word token as Devanagari, Latin or numeric."""
    devanagari = latin = numeric = 0
    for token in tokens:
        if any("\u0900" <= char <= "\u097f" for char in token):
            devanagari += 1
        elif any(char.isascii() and char.isalpha() for char in token):
            latin += 1
        elif any(char.isdigit() for char in token):
            numeric += 1
    total = devanagari + latin + numeric
    if not total:
        return ScriptShare(devanagari=0.0, latin=0.0, numeric=0.0)
    return ScriptShare(
        devanagari=round(devanagari / total, 4),
        latin=round(latin / total, 4),
        numeric=round(numeric / total, 4),
    )


def _zipf(freq: Counter) -> list[ZipfPoint]:
    counts = [count for _, count in freq.most_common()]
    if not counts:
        return []
    points = [
        ZipfPoint(rank=rank, freq=counts[rank - 1])
        for rank in _ZIPF_RANKS
        if rank <= len(counts)
    ]
    if points[-1].rank != len(counts):
        points.append(ZipfPoint(rank=len(counts), freq=counts[-1]))
    return points


def _ngram_counter(docs: list[dict], n: int, remove_stopwords: bool) -> Counter:
    counter: Counter = Counter()
    for doc in docs:
        for sentence in _doc_sentences(doc):
            for index in range(len(sentence) - n + 1):
                gram = sentence[index:index + n]
                if remove_stopwords and any(token in HINDI_STOPWORDS for token in gram):
                    continue
                counter[" ".join(gram)] += 1
    return counter


def _code_mixed_examples(docs: list[dict]) -> list[str]:
    mixed: list[str] = []
    latin_only: list[str] = []
    seen: set[str] = set()
    for doc in docs:
        for example in doc.get("code_mixed_examples") or []:
            example = str(example).strip()
            if not example or example in seen:
                continue
            seen.add(example)
            if re.search(r"[\u0900-\u097f]", example):
                mixed.append(example)
            else:
                latin_only.append(example)
    if mixed or latin_only:
        return (mixed + latin_only)[:5]
    # Fallback for stats.json files produced without per-document examples.
    for doc in docs:
        for sentence in _doc_sentences(doc):
            text = " ".join(sentence)
            if re.search(r"[A-Za-z]", text):
                latin_only.append(text)
                if len(latin_only) >= 5:
                    return latin_only
    return latin_only


def _build_stats(
    docs: list[dict],
    *,
    top_n: int,
    ngram: int,
    remove_stopwords: bool,
    generated_at: Optional[str] = None,
    schema_version: int = 1,
    mock: bool = False,
) -> CorpusStatsResponse:
    included = [doc for doc in docs if _doc_sentences(doc)]
    tokens = [token for doc in included for token in _doc_tokens(doc)]
    freq = Counter(tokens)
    num_tokens = len(tokens)
    num_sentences = sum(len(_doc_sentences(doc)) for doc in included)
    vocab_size = len(freq)
    hapax_count = sum(1 for count in freq.values() if count == 1)

    top_tokens = [
        FreqItem(item=item, count=count)
        for item, count in freq.most_common()
        if not (remove_stopwords and item in HINDI_STOPWORDS)
    ][:top_n]

    ngrams = _ngram_counter(included, ngram, remove_stopwords).most_common(top_n)
    doc_lengths = [len(_doc_tokens(doc)) for doc in included]
    sentence_lengths = [
        len(sentence) for doc in included for sentence in _doc_sentences(doc)
    ]
    word_lengths = [len(token) for token in tokens]

    category_counts = Counter(doc.get("category") or "general" for doc in included)
    source_counts = Counter(doc.get("source") or "Unknown" for doc in included)

    english_tokens = sum(1 for token in tokens if re.search(r"[A-Za-z]", token))
    numeric_tokens = sum(1 for token in tokens if any(char.isdigit() for char in token))

    return CorpusStatsResponse(
        schema_version=schema_version,
        num_docs=len(included),
        num_sentences=num_sentences,
        num_tokens=num_tokens,
        vocab_size=vocab_size,
        hapax_count=hapax_count,
        type_token_ratio=round(vocab_size / num_tokens, 4) if num_tokens else 0.0,
        avg_doc_len_tokens=round(num_tokens / len(included), 1) if included else 0.0,
        avg_sentence_len_tokens=round(num_tokens / num_sentences, 1) if num_sentences else 0.0,
        category_counts=dict(category_counts),
        source_counts=dict(source_counts),
        top_tokens=top_tokens,
        ngram=ngram,
        top_ngrams=[FreqItem(item=item, count=count) for item, count in ngrams],
        zipf=_zipf(freq),
        word_frequency=[
            WordFrequencyItem(rank=rank, item=item, count=count)
            for rank, (item, count) in enumerate(freq.most_common(), start=1)
        ],
        coverage_curve=_coverage_curve(freq),
        doc_length_histogram=_histogram(doc_lengths, _DOC_BINS),
        sentence_length_distribution=_histogram(sentence_lengths, _SENTENCE_BINS),
        sentence_length_summary=_summary(sentence_lengths),
        word_length_distribution=_histogram(word_lengths, _WORD_BINS),
        word_length_summary=_summary(word_lengths),
        script_share=_script_share(tokens),
        token_script_share=_token_script_share(tokens),
        english_or_codemixed_pct=round(english_tokens / num_tokens, 4) if num_tokens else 0.0,
        numeric_token_pct=round(numeric_tokens / num_tokens, 4) if num_tokens else 0.0,
        top_units=[FreqItem(**item) for item in lexicon_counts(freq, UNIT_TERMS)],
        top_chemicals=[FreqItem(**item) for item in chemical_counts(freq)],
        code_mixed_examples=_code_mixed_examples(included),
        generated_at=generated_at,
        mock=mock,
    )


def stats(req: CorpusStatsRequest) -> CorpusStatsResponse:
    payload = _load_stats()
    docs = _filter_docs(payload, req)
    metadata = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    return _build_stats(
        docs,
        top_n=req.top_n,
        ngram=req.ngram,
        remove_stopwords=req.remove_stopwords,
        generated_at=metadata.get("generated_at"),
        schema_version=int(payload.get("schema_version", 1) or 1),
    )


def analyze_uploaded(req: CorpusAnalyzeRequest) -> CorpusStatsResponse:
    """Run the real corpus pipeline on an uploaded .txt/.md file."""
    suffix = Path(req.filename or "").suffix.lower()
    if suffix not in _UPLOAD_EXTENSIONS:
        raise _upload_error(
            422,
            "CORPUS_FILE_TYPE",
            "Only plain-text .txt or .md files can be analysed.",
        )
    if not req.text.strip():
        raise _upload_error(422, "CORPUS_TEXT_EMPTY", "The uploaded file has no text.")
    if len(req.text.encode("utf-8")) > _MAX_UPLOAD_BYTES:
        raise _upload_error(
            413,
            "CORPUS_TEXT_TOO_LARGE",
            "The uploaded file is larger than 2 MB.",
        )

    text = normalize(req.text)
    sentences: list[list[str]] = []
    for sentence in split_sentences(text):
        tokens = [token.casefold() for token in tokenize(sentence) if is_word_token(token)]
        if tokens:
            sentences.append(tokens)
    if not sentences:
        raise _upload_error(
            422,
            "CORPUS_TEXT_EMPTY",
            "The uploaded file has no word tokens to analyse.",
        )

    doc = {
        "id": Path(req.filename).stem or "uploaded",
        "source": "Uploaded",
        "category": "general",
        "num_tokens": sum(len(sentence) for sentence in sentences),
        "num_sentences": len(sentences),
        "sentences": sentences,
        "code_mixed_examples": [
            sentence.strip()
            for sentence in split_sentences(text)
            if re.search(r"[A-Za-z]", sentence)
        ][:5],
    }
    return _build_stats(
        [doc],
        top_n=req.top_n,
        ngram=req.ngram,
        remove_stopwords=req.remove_stopwords,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
