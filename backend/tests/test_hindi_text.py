from app.nlp.hindi_text import content_tokens, normalize, split_sentences, tokenize


def test_normalize_zero_width_and_nukta():
    assert normalize("गे\u200dहूं") == "गेहूं"
    assert normalize("\u095b") == "\u091c\u093c"  # precomposed ज़ becomes ज + nukta


def test_normalize_digits_and_pipe_danda():
    assert normalize("२.५ ली.") == "2.5 ली."
    assert normalize("रोग है | अगला") == "रोग है। अगला"


def test_tokenize_abbreviations_decimals_and_danda():
    assert tokenize("प्रति हेक्टेयर 2.5 कि.ग्रा. यूरिया डालें।") == [
        "प्रति", "हेक्टेयर", "2.5", "कि.ग्रा.", "यूरिया", "डालें", "।"]
    assert tokenize("5मि.ली. दवा") == ["5", "मि.ली.", "दवा"]


def test_tokenize_code_mixed_and_numbers():
    assert tokenize("NPK 19:19:19 और PM-KISAN ₹6,000") == [
        "NPK", "19", ":", "19", ":", "19", "और", "PM-KISAN", "₹", "6,000"]


def test_split_sentences_protects_abbreviations_and_decimals():
    text = "रोग दिखते ही 2.5 मि.ली. दवा डालें। अगला वाक्य? ठीक है।"
    assert split_sentences(text) == ["रोग दिखते ही 2.5 मि.ली. दवा डालें।", "अगला वाक्य?", "ठीक है।"]


def test_split_sentences_protects_hectare_and_gram_abbreviations():
    text = "2.5 ग्रा. दवा प्रति हे. डालें। अगला वाक्य?"
    assert split_sentences(text) == ["2.5 ग्रा. दवा प्रति हे. डालें।", "अगला वाक्य?"]


def test_content_tokens_drop_stopwords_and_punctuation():
    assert content_tokens("गेहूं की पत्तियों पर पीली धारियां दिख रही हैं।") == [
        "गेहूं", "पत्तियों", "पीली", "धारियां"]
