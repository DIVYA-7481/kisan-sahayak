"""Shared Hindi (Devanagari) text utilities.

Every module normalizes and tokenizes through this file so offsets, abbreviations
(मि.ली., कि.ग्रा.), decimals (2.5), the danda "।" and code-mixed tokens behave identically.
"""
import re
import unicodedata

# "हे." also protects the common phrase "प्रति हे." during sentence splitting.
ABBREVIATIONS = (
    "मि.ली.", "कि.ग्रा.", "से.मी.", "मि.मी.", "क्वि.", "ग्रा.", "हे.", "रु.", "डॉ.", "ली.",
)

_ZERO_WIDTH = {ord(c): None for c in "\u200b\u200c\u200d\u2060\ufeff"}
_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_PIPE_DANDA = re.compile(r"[ \t]*\|[ \t]*")

_DEV = "\u0900-\u0963\u0970-\u097f"                      # Devanagari letters/marks (no danda, no digits)
_WORDCH = "\u0900-\u0963\u0966-\u097fA-Za-z0-9_"        # word characters incl. Devanagari digits
_ABBR = "|".join(re.escape(a) for a in sorted(ABBREVIATIONS, key=len, reverse=True))
_NUM = r"\d+(?:,\d{2,3})*(?:\.\d+)?"                     # 2.5  6,000  1,00,000
_WORD = "[" + _WORDCH + "]+"

TOKEN_RE = re.compile(
    "(?<![" + _DEV + "A-Za-z])(?:" + _ABBR + ")"
    + "|" + _NUM + r"(?!\d)(?:(?=" + _ABBR + ")|(?![" + _DEV + "]))"
    + "|" + _WORD + "(?:-" + _WORD + ")*"
    + r"|\S"
)

_PLACEHOLDER = "\ue000"
_ABBR_PROTECT = re.compile("(?<![" + _DEV + "A-Za-z])(?:" + _ABBR + ")")
_DECIMAL = re.compile(r"(?<=\d)\.(?=\d)")
_SENT_SPLIT = re.compile(r"(?<=[।॥?!])(?![।॥?!])\s*|(?<=\.)\s+|\s*\n\s*")


def normalize(text: str, map_digits: bool = True) -> str:
    """NFC, strip zero-width chars, Devanagari digits to ASCII, '|' to '।', collapse whitespace."""
    text = (text or "").translate(_ZERO_WIDTH)
    text = unicodedata.normalize("NFC", text)  # also decomposes precomposed nukta letters (U+0958..095F)
    if map_digits:
        text = text.translate(_DEV_DIGITS)
    text = _PIPE_DANDA.sub("। ", text)
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def tokenize_with_spans(text: str) -> list[tuple[str, int, int]]:
    """Tokens with (start, end) offsets. Caller must pass already-normalized text."""
    return [(m.group(0), m.start(), m.end()) for m in TOKEN_RE.finditer(text)]


def tokenize(text: str, normalize_first: bool = True) -> list[str]:
    if normalize_first:
        text = normalize(text)
    return [t for t, _, _ in tokenize_with_spans(text)]


def split_sentences(text: str) -> list[str]:
    """Split on । ॥ ? ! and on '.' followed by whitespace, protecting abbreviations and decimals."""
    t = normalize(text)
    t = _ABBR_PROTECT.sub(lambda m: m.group(0).replace(".", _PLACEHOLDER), t)
    t = _DECIMAL.sub(_PLACEHOLDER, t)
    parts = [p.replace(_PLACEHOLDER, ".").strip() for p in _SENT_SPLIT.split(t)]
    return [p for p in parts if p]


def is_word_token(token: str) -> bool:
    return any(ch.isalnum() for ch in token)


HINDI_STOPWORDS = frozenset(normalize(w) for w in """
के का की कि को में से पर है हैं था थे थी हो होता होती होते और या एवं तथा भी तो ही ने यह ये वह वे
इस उस इन उन जो जब तक कर करें करना करने करता करते रहा रही रहे लिए साथ बाद कुछ सभी अपने अपना
आप मैं मेरे मेरी हम क्या कैसे कब कहां कहाँ दिख दिखाई देती देते जाती जाते जा सकता सकते चाहिए
बहुत वाली वाला वाले द्वारा अथवा किन्तु परन्तु लेकिन
""".split())


def content_tokens(text: str) -> list[str]:
    """Casefolded word tokens without stopwords or punctuation."""
    return [
        t.casefold() for t in tokenize(text)
        if is_word_token(t) and t.casefold() not in HINDI_STOPWORDS
    ]
