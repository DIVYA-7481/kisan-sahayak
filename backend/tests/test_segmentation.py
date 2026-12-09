"""Sentence segmentation (app/nlp/hindi_text.split_sentences), used by the corpus stats, LM, NER and chat."""
import json
from pathlib import Path

import pytest

from app.nlp.hindi_text import normalize, split_sentences

ROOT = Path(__file__).resolve().parents[2]


def _seed_answers() -> list[str]:
    path = ROOT / "data" / "retrieval" / "kcc_seed.jsonl"
    return [json.loads(line)["answer"] for line in path.read_text("utf-8").splitlines() if line.strip()]


@pytest.mark.parametrize("text,expected", [
    # danda, double danda, ? and ! end sentences
    ("पहला वाक्य। दूसरा वाक्य॥ तीसरा!", ["पहला वाक्य।", "दूसरा वाक्य॥", "तीसरा!"]),
    # repeated terminators stay with their sentence
    ("क्या करें?? ठीक है।", ["क्या करें??", "ठीक है।"]),
    # a newline is a hard boundary (advisories are often one instruction per line)
    ("पंक्ति एक\nपंक्ति दो", ["पंक्ति एक", "पंक्ति दो"]),
    # "|" typed instead of the danda
    ("रोग है | अगला", ["रोग है।", "अगला"]),
    # decimals and unit abbreviations do not end a sentence ...
    ("रोग दिखते ही 2.5 मि.ली. दवा डालें। अगला वाक्य?", ["रोग दिखते ही 2.5 मि.ली. दवा डालें।", "अगला वाक्य?"]),
    ("१२.५ कि.ग्रा. डालें। ठीक", ["12.5 कि.ग्रा. डालें।", "ठीक"]),
    ("डॉ. शर्मा आए। फिर गए।", ["डॉ. शर्मा आए।", "फिर गए।"]),
    ("5,000 रु. प्रति हे. मिलेंगे। आवेदन करें।", ["5,000 रु. प्रति हे. मिलेंगे।", "आवेदन करें।"]),
    # ... but "." followed by whitespace does (English and code-mixed text)
    ("मात्रा 2.5 मि.ली. है. अगला", ["मात्रा 2.5 मि.ली. है.", "अगला"]),
    ("Use 2 ml. Then spray.", ["Use 2 ml.", "Then spray."]),
    ("वाक्य... अगला", ["वाक्य...", "अगला"]),
    # the demo query is one sentence (the comma does not split)
    ("टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?", ["टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?"]),
])
def test_split_sentences(text, expected):
    assert split_sentences(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "\n\n", "​‌"])
def test_blank_text_has_no_sentences(text):
    assert split_sentences(text) == []


def test_punctuation_only_text_is_kept_as_one_fragment():
    # Callers that need words must check is_word_token; the splitter itself never drops characters.
    assert split_sentences("।।") == ["।।"]


def test_segmentation_loses_no_characters_on_the_seed_answers():
    for text in _seed_answers():
        sentences = split_sentences(text)
        assert sentences, text
        assert all(s == s.strip() and s for s in sentences)
        assert "" not in "".join(sentences)  # the abbreviation placeholder never leaks
        assert "".join("".join(sentences).split()) == "".join(normalize(text).split()), text


def test_multi_sentence_advisory():
    advisory = (
        "गेहूं की फसल में पीला रतुआ रोग होने पर पत्तियों पर पीली धारियां दिखाई देती हैं। "
        "ठंडा और नम मौसम रोग के फैलाव के लिए अनुकूल होता है। "
        "रोग दिखते ही प्रोपिकोनाज़ोल 25 ईसी की 1 मि.ली. मात्रा प्रति लीटर पानी में घोलकर छिड़काव करें। "
        "आवश्यकता होने पर 15 दिन बाद छिड़काव दोहराएं।"
    )
    sentences = split_sentences(advisory)
    assert len(sentences) == 4
    assert sentences[2].endswith("छिड़काव करें।") and "1 मि.ली." in sentences[2]
