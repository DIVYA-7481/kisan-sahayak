"""Tokenization and normalization rules from app/nlp/hindi_text.py (every module depends on them)."""
import json
from pathlib import Path

import pytest

from app.nlp.hindi_text import (
    HINDI_STOPWORDS,
    content_tokens,
    is_word_token,
    normalize,
    tokenize,
    tokenize_with_spans,
)

ROOT = Path(__file__).resolve().parents[2]
DEMO_QUERY = "टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?"


def _seed_texts() -> list[str]:
    rows = [json.loads(line) for line in (ROOT / "data" / "retrieval" / "kcc_seed.jsonl").read_text("utf-8").splitlines()
            if line.strip()]
    return [row["question"] for row in rows] + [row["answer"] for row in rows]


@pytest.mark.parametrize("text,expected", [
    (DEMO_QUERY, ["टमाटर", "की", "पत्तियों", "पर", "काले", "धब्बे", "आ", "गए", "हैं", ",", "क्या", "करूँ", "?"]),
    # Indian digit grouping and abbreviations ending in "." stay single tokens
    ("1,00,000 रु. प्रति हे. मिलेगा।", ["1,00,000", "रु.", "प्रति", "हे.", "मिलेगा", "।"]),
    ("डॉ. शर्मा ने कहा।", ["डॉ.", "शर्मा", "ने", "कहा", "।"]),
    # a number glued to a unit is split, the unit abbreviation is kept whole
    ("5मि.ली./लीटर", ["5", "मि.ली.", "/", "लीटर"]),
    ("2.5kg", ["2.5", "kg"]),
    ("50%", ["50", "%"]),
    # hyphenated names stay one token; numeric ranges do not (the NER DOSAGE rule rebuilds them)
    ("ई-केवाईसी और PM-KISAN", ["ई-केवाईसी", "और", "PM-KISAN"]),
    ("15-20 दिन बाद", ["15", "-", "20", "दिन", "बाद"]),
    # Hinglish and code-mixed text keep Latin tokens as written
    ("aaj tamatar ka rate kya hai", ["aaj", "tamatar", "ka", "rate", "kya", "hai"]),
    ("PM Kisan की next installment कब आएगी?", ["PM", "Kisan", "की", "next", "installment", "कब", "आएगी", "?"]),
    # Devanagari digits are mapped to ASCII before tokenizing
    ("३५°C तापमान", ["35", "°", "C", "तापमान"]),
])
def test_tokenize_expected_tokens(text, expected):
    assert tokenize(text) == expected


def test_matras_and_conjuncts_never_split_a_word():
    # Vowel signs (matras), virama conjuncts, nukta and chandrabindu are not \w in many regex engines.
    for word in ["पत्तियों", "क्षेत्र", "ज़मीन", "गेहूँ", "प्रोपिकोनाज़ोल", "कृषि", "श्रीअन्न"]:
        assert tokenize(word) == [normalize(word)], word


@pytest.mark.parametrize("text", [DEMO_QUERY, "रोग: 2.5 मि.ली. प्रति लीटर, NPK 19:19:19 | अगला ₹6,000", *_seed_texts()[:40]])
def test_spans_point_back_into_the_normalized_text(text):
    normalized = normalize(text)
    spans = tokenize_with_spans(normalized)
    previous_end = 0
    for token, start, end in spans:
        assert normalized[start:end] == token
        assert start >= previous_end  # ordered and non-overlapping
        previous_end = end


def test_tokens_cover_every_visible_character():
    """No character is silently dropped: tokens joined == normalized text without whitespace."""
    for text in _seed_texts():
        normalized = normalize(text)
        assert "".join(tokenize(normalized, normalize_first=False)) == "".join(normalized.split()), text


def test_normalize_is_idempotent_and_collapses_whitespace():
    raw = "  गे‍हूं \t की   फसल\n\n\n\nअगला | वाक्य ﻿"
    once = normalize(raw)
    assert once == "गेहूं की फसल\n\nअगला। वाक्य"
    assert normalize(once) == once
    for text in _seed_texts():
        assert normalize(normalize(text)) == normalize(text)


def test_normalize_can_keep_devanagari_digits():
    assert normalize("२.५ ली.", map_digits=False) == "२.५ ली."
    assert normalize("२.५ ली.") == "2.5 ली."


def test_normalize_handles_empty_and_none():
    assert normalize("") == ""
    assert normalize(None) == ""  # type: ignore[arg-type]
    assert tokenize("   ") == []


def test_chandrabindu_and_anusvara_are_not_unified():
    """Current policy (see PROJECT_STATE open TODOs): गेहूँ and गेहूं are different tokens."""
    assert tokenize("गेहूँ") != tokenize("गेहूं")


@pytest.mark.xfail(strict=True, reason="Open TODO: URLs/domains are split into pieces; add a URL token rule.")
def test_urls_stay_one_token():
    assert tokenize("pmkisan.gov.in पर जाएं")[0] == "pmkisan.gov.in"


def test_is_word_token_and_content_tokens():
    assert is_word_token("गेहूं") and is_word_token("2.5") and is_word_token("PM-KISAN")
    assert not is_word_token("।") and not is_word_token(",") and not is_word_token("?")
    tokens = content_tokens("PM Kisan की NEXT किस्त कब आएगी?")
    assert tokens == ["pm", "kisan", "next", "किस्त", "आएगी"]  # Latin casefolded, stopwords/punctuation gone
    assert not set(tokens) & HINDI_STOPWORDS


def test_stopwords_are_stored_normalized():
    assert all(word == normalize(word) for word in HINDI_STOPWORDS)
