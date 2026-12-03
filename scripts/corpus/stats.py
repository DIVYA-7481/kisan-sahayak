"""Corpus statistics: TTR, frequencies, coverage, distributions and lexicons."""
from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional, Sequence

from app.nlp.hindi_text import HINDI_STOPWORDS, is_word_token, normalize, split_sentences, tokenize
from app.nlp.lexicons import UNIT_TERMS, chemical_counts as _chemical_counts, lexicon_counts as _lexicon_counts

from .ingest import read_jsonl
from .metadata import canonical_category

SCHEMA_VERSION = 1
PIPELINE_NAME = "scripts.corpus"

DOC_BINS = ((0, 50), (51, 100), (101, 200), (201, 300), (301, 500), (501, 1000), (1001, None))
SENTENCE_BINS = ((1, 5), (6, 10), (11, 15), (16, 20), (21, 30), (31, 40), (41, 50), (51, None))
WORD_BINS = ((1, 2), (3, 4), (5, 6), (7, 8), (9, 10), (11, None))
COVERAGE_TARGETS = (0.10, 0.25, 0.50, 0.90, 0.95)


def word_tokens(text: str) -> list[str]:
    """Casefolded word tokens; punctuation and the danda are excluded."""
    return [token.casefold() for token in tokenize(text) if is_word_token(token)]


def sentence_tokens(text: str) -> list[list[str]]:
    result = []
    for sentence in split_sentences(text):
        tokens = word_tokens(sentence)
        if tokens:
            result.append(tokens)
    return result


def code_mixed_sentences(text: str) -> list[str]:
    examples = []
    for sentence in split_sentences(text):
        sentence = sentence.strip()
        if sentence and re.search(r"[A-Za-z]", sentence):
            examples.append(sentence)
    return examples


def _histogram(values: Sequence[int], bins: Sequence[tuple[int, Optional[int]]]) -> list[dict]:
    total = len(values)
    result = []
    for lower, upper in bins:
        if upper is None:
            count = sum(1 for value in values if value >= lower)
        else:
            count = sum(1 for value in values if lower <= value <= upper)
        result.append({
            "lower": lower,
            "upper": upper,
            "count": count,
            "share": round(count / total, 4) if total else 0.0,
        })
    return result


def _summary(values: Sequence[int]) -> dict:
    if not values:
        return {"mean": 0.0, "median": 0.0, "p90": 0.0, "min": 0, "max": 0}
    ordered = sorted(values)
    p90_index = max(0, min(len(ordered) - 1, int(len(ordered) * 0.9) - 1))
    return {
        "mean": round(sum(ordered) / len(ordered), 1),
        "median": round(float(statistics.median(ordered)), 1),
        "p90": ordered[p90_index],
        "min": ordered[0],
        "max": ordered[-1],
    }


def _coverage_curve(freq: Counter, targets: Sequence[float] = COVERAGE_TARGETS) -> list[dict]:
    total = sum(freq.values())
    ranked = freq.most_common()
    cumulative = 0
    types = 0
    curve = []
    for target in targets:
        threshold = total * target
        while types < len(ranked) and cumulative < threshold:
            cumulative += ranked[types][1]
            types += 1
        curve.append({
            "target": target,
            "types": types,
            "tokens": cumulative,
            "share": round(cumulative / total, 4) if total else 0.0,
        })
    return curve


def _zipf(freq: Counter) -> list[dict]:
    counts = [count for _, count in freq.most_common()]
    if not counts:
        return []
    ranks = (1, 2, 3, 4, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987,
             1597, 2584, 4181, 6765, 10946)
    points = [{"rank": rank, "freq": counts[rank - 1]} for rank in ranks if rank <= len(counts)]
    if points[-1]["rank"] != len(counts):
        points.append({"rank": len(counts), "freq": counts[-1]})
    return points


def _script_share(tokens: Sequence[str]) -> dict:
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
        return {"devanagari": 0.0, "latin": 0.0, "numeric": 0.0}
    return {
        "devanagari": round(devanagari / total, 4),
        "latin": round(latin / total, 4),
        "numeric": round(numeric / total, 4),
    }


def _token_script_share(tokens: Sequence[str]) -> dict:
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
        return {"devanagari": 0.0, "latin": 0.0, "numeric": 0.0}
    return {
        "devanagari": round(devanagari / total, 4),
        "latin": round(latin / total, 4),
        "numeric": round(numeric / total, 4),
    }


def _top_ngrams(
    sentences: Sequence[Sequence[str]], n: int, top_n: int = 50, remove_stopwords: bool = False
) -> list[dict]:
    counter: Counter = Counter()
    for sentence in sentences:
        for index in range(len(sentence) - n + 1):
            gram = sentence[index:index + n]
            if remove_stopwords and any(token in HINDI_STOPWORDS for token in gram):
                continue
            counter[" ".join(gram)] += 1
    return [{"item": item, "count": count} for item, count in counter.most_common(top_n)]


def _pick_code_mixed_examples(doc_entries: Sequence[dict], limit: int = 5) -> list[str]:
    mixed, latin_only, seen = [], [], set()
    for entry in doc_entries:
        for example in entry.get("code_mixed_examples", []):
            example = example.strip()
            if not example or example in seen:
                continue
            seen.add(example)
            if re.search(r"[\u0900-\u097f]", example):
                mixed.append(example)
            else:
                latin_only.append(example)
    return (mixed + latin_only)[:limit]


def _cleaning_summary(docs: Sequence[dict]) -> dict:
    summary = {
        "english_fragments": 0,
        "english_tokens": 0,
        "english_removed_segments": 0,
        "removed_lines": 0,
        "docs_with_html": 0,
        "docs_with_english": 0,
    }
    for doc in docs:
        cleaning = doc.get("cleaning") or {}
        for key in ("english_fragments", "english_tokens", "english_removed_segments", "removed_lines"):
            summary[key] += int(cleaning.get(key, 0) or 0)
        if cleaning.get("had_html"):
            summary["docs_with_html"] += 1
        if int(cleaning.get("english_fragments", 0) or 0):
            summary["docs_with_english"] += 1
    return summary


def compute_stats(
    docs: Iterable[dict],
    top_n: int = 20,
    ngram: int = 2,
    include_documents: bool = True,
    generated_at: Optional[str] = None,
    remove_stopwords: bool = False,
) -> dict:
    """Compute the full ``stats.json`` payload from cleaned docs."""
    docs = list(docs)
    top_n = max(1, min(200, int(top_n)))
    doc_entries: list[dict] = []
    all_tokens: list[str] = []
    all_sentences: list[list[str]] = []
    doc_lengths: list[int] = []

    for index, doc in enumerate(docs):
        text = str(doc.get("text") or "")
        sentences = sentence_tokens(text)
        if not sentences:
            continue
        tokens = [token for sentence in sentences for token in sentence]
        entry = {
            "id": doc.get("id") or f"doc-{index:04d}",
            "source": doc.get("source") or "Unknown",
            "category": canonical_category(doc.get("category")) or doc.get("category") or "general",
            "num_tokens": len(tokens),
            "num_sentences": len(sentences),
            "sentences": sentences,
            "code_mixed_examples": code_mixed_sentences(text)[:5],
        }
        doc_entries.append(entry)
        all_tokens.extend(tokens)
        all_sentences.extend(sentences)
        doc_lengths.append(len(tokens))

    freq = Counter(all_tokens)
    num_tokens = len(all_tokens)
    vocab_size = len(freq)
    hapax_count = sum(1 for count in freq.values() if count == 1)
    sentence_lengths = [len(sentence) for sentence in all_sentences]
    word_lengths = [len(token) for token in all_tokens]
    ngrams = {
        str(size): _top_ngrams(
            all_sentences, size, top_n=50, remove_stopwords=remove_stopwords
        )
        for size in (2, 3)
    }
    selected_ngram = ngram if ngram in (2, 3) else 2

    category_counts = dict(Counter(entry["category"] for entry in doc_entries))
    source_counts = dict(Counter(entry["source"] for entry in doc_entries))
    english_tokens = sum(1 for token in all_tokens if re.search(r"[A-Za-z]", token))
    numeric_tokens = sum(1 for token in all_tokens if any(char.isdigit() for char in token))

    payload = {
        "schema_version": SCHEMA_VERSION,
        "num_docs": len(doc_entries),
        "num_sentences": len(all_sentences),
        "num_tokens": num_tokens,
        "vocab_size": vocab_size,
        "hapax_count": hapax_count,
        "type_token_ratio": round(vocab_size / num_tokens, 4) if num_tokens else 0.0,
        "avg_doc_len_tokens": round(num_tokens / len(doc_entries), 1) if doc_entries else 0.0,
        "avg_sentence_len_tokens": round(num_tokens / len(all_sentences), 1) if all_sentences else 0.0,
        "category_counts": category_counts,
        "source_counts": source_counts,
        "top_tokens": [{"item": item, "count": count} for item, count in freq.most_common(top_n)],
        "ngram": selected_ngram,
        "top_ngrams": ngrams[str(selected_ngram)][:top_n],
        "zipf": _zipf(freq),
        "doc_length_histogram": _histogram(doc_lengths, DOC_BINS),
        "script_share": _script_share(all_tokens),
        "token_script_share": _token_script_share(all_tokens),
        "code_mixed_examples": _pick_code_mixed_examples(doc_entries),
        "word_frequency": [
            {"rank": rank, "item": item, "count": count}
            for rank, (item, count) in enumerate(freq.most_common(), start=1)
        ],
        "coverage_curve": _coverage_curve(freq),
        "sentence_length_distribution": _histogram(sentence_lengths, SENTENCE_BINS),
        "sentence_length_summary": _summary(sentence_lengths),
        "word_length_distribution": _histogram(word_lengths, WORD_BINS),
        "word_length_summary": _summary(word_lengths),
        "english_or_codemixed_pct": round(english_tokens / num_tokens, 4) if num_tokens else 0.0,
        "numeric_token_pct": round(numeric_tokens / num_tokens, 4) if num_tokens else 0.0,
        "top_units": _lexicon_counts(freq, set(UNIT_TERMS)),
        "top_chemicals": _chemical_counts(freq),
        "ngrams": ngrams,
        "cleaning": _cleaning_summary(docs),
        "metadata": {
            "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "pipeline": PIPELINE_NAME,
            "schema_version": SCHEMA_VERSION,
            "input_documents": len(docs),
            "documents_with_text": len(doc_entries),
            "source_files": len({doc.get("path") for doc in docs if doc.get("path")}),
            "stopwords": len(HINDI_STOPWORDS),
            "token_definition": (
                "casefolded word tokens (Devanagari/Latin/digits); abbreviations and decimals "
                "stay single tokens; punctuation and danda excluded"
            ),
        },
        "mock": False,
    }
    if include_documents:
        payload["documents"] = doc_entries
    return payload


def write_stats(payload: dict, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def build_stats(docs_path: Path, stats_path: Path, top_n: int = 20, ngram: int = 2) -> dict:
    docs = read_jsonl(docs_path)
    payload = compute_stats(docs, top_n=top_n, ngram=ngram)
    write_stats(payload, stats_path)
    return payload
