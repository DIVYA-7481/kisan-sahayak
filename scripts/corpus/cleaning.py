"""HTML stripping, boilerplate removal and Hindi corpus cleaning.

English fragments are tagged and counted *before* removal. Short inline Latin
terms (PM-KISAN, NPK, e-KYC) are retained as code-mixed text; English-only
sentences and mostly-English boilerplate are dropped and logged.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Iterable, Optional

from app.nlp.hindi_text import normalize

from .encoding import fix_line_endings

_SKIP_TAGS = {
    "script", "style", "noscript", "template", "svg", "nav", "header", "footer",
    "aside", "form", "iframe", "canvas", "object", "embed",
}
_SKIP_MARKERS = (
    "nav", "menu", "footer", "header", "sidebar", "breadcrumb", "cookie",
    "share", "social", "banner", "advert", "promo", "modal", "popup",
)
_VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
_BLOCK_TAGS = {
    "address", "article", "blockquote", "div", "dl", "dt", "dd", "fieldset",
    "figcaption", "figure", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "li",
    "main", "ol", "p", "pre", "section", "table", "tbody", "td", "tfoot",
    "th", "thead", "tr", "ul", "br",
}

_ENGLISH_RE = re.compile(r"[A-Za-z][A-Za-z0-9&'’./-]*(?:[ \t]+[A-Za-z][A-Za-z0-9&'’./-]*)*")
_HTML_TAG_RE = re.compile(r"<[a-zA-Z!/][^>]*>")
_LINE_SPLIT_RE = re.compile(r"(?<=[।॥?!])\s+|(?<=\.)\s+(?=[A-Z])")
_PAGE_RE = re.compile(
    r"^\s*(?:page|पृष्ठ|पेज)\s*[-–—:]?\s*\d+(?:\s*(?:of|/|से)\s*\d+)?\s*$",
    re.IGNORECASE,
)
_BARE_NUMBER_RE = re.compile(r"^\s*[-–—(\[]?\s*\d{1,4}\s*[.)]?\s*[-–—)\]]?\s*$")
_URL_RE = re.compile(r"^\s*(?:https?://|www\.)\S+\s*$", re.IGNORECASE)
_EMAIL_RE = re.compile(r"^\s*\S+@\S+\.\S+\s*$")
_COPYRIGHT_RE = re.compile(r"(?:©|copyright|all rights reserved|सर्वाधिकार)", re.IGNORECASE)


@dataclass
class EnglishFragment:
    text: str
    start: int
    end: int
    words: int


@dataclass
class CleanedText:
    text: str
    english_fragments: list[EnglishFragment] = field(default_factory=list)
    english_removed_segments: list[str] = field(default_factory=list)
    removed_lines: list[str] = field(default_factory=list)
    had_html: bool = False

    @property
    def english_fragment_count(self) -> int:
        return len(self.english_fragments)

    @property
    def english_token_count(self) -> int:
        return sum(fragment.words for fragment in self.english_fragments)


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._title_parts: list[str] = []
        self._in_title = False
        self._skip_depth = 0

    def _is_skip(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> bool:
        if tag in _SKIP_TAGS:
            return True
        for key, value in attrs:
            if key.casefold() not in {"class", "id", "role", "aria-label"}:
                continue
            haystack = str(value or "").casefold()
            if any(marker in haystack for marker in _SKIP_MARKERS):
                return True
        return False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        tag = tag.casefold()
        if tag == "title":
            self._in_title = True
        if self._skip_depth:
            if tag not in _VOID_TAGS:
                self._skip_depth += 1
            return
        if self._is_skip(tag, attrs):
            if tag not in _VOID_TAGS:
                self._skip_depth = 1
            return
        if tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        tag = tag.casefold()
        if self._skip_depth:
            return
        if tag == "title":
            self._in_title = False
        if tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.casefold()
        if tag == "title":
            self._in_title = False
        if self._skip_depth:
            self._skip_depth -= 1
            return
        if tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_title:
            self._title_parts.append(data)
            return
        self._parts.append(data)

    def text(self) -> str:
        text = "".join(self._parts)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r" *\n *", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def title(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self._title_parts)).strip()


def extract_html_text(html_text: str) -> tuple[str, str]:
    """Return visible body text and the ``<title>`` (both may be empty)."""
    parser = _HTMLTextExtractor()
    parser.feed(html_text or "")
    parser.close()
    return parser.text(), parser.title()


def strip_html(html_text: str) -> str:
    return extract_html_text(html_text)[0]


def find_english_fragments(text: str) -> list[EnglishFragment]:
    fragments = []
    for match in _ENGLISH_RE.finditer(text or ""):
        value = match.group(0)
        words = len(re.findall(r"[A-Za-z][A-Za-z0-9&'’./-]*", value))
        if words:
            fragments.append(EnglishFragment(value, match.start(), match.end(), words))
    return fragments


def tag_english_fragments(text: str) -> tuple[str, list[EnglishFragment]]:
    """Wrap every Latin run in ``<EN>...</EN>`` and return the fragment audit list."""
    fragments = find_english_fragments(text)
    if not fragments:
        return text or "", []
    parts: list[str] = []
    cursor = 0
    for fragment in fragments:
        parts.append(text[cursor:fragment.start])
        parts.append(f"<EN>{fragment.text}</EN>")
        cursor = fragment.end
    parts.append(text[cursor:])
    return "".join(parts), fragments


def strip_english_tags(text: str) -> str:
    return (text or "").replace("<EN>", "").replace("</EN>", "")


def _script_counts(text: str) -> tuple[int, int]:
    devanagari = sum(1 for ch in text if "\u0900" <= ch <= "\u097f")
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    return devanagari, latin


def _english_word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z][A-Za-z0-9&'’./-]*", text or ""))


def remove_english_only_segments(text: str) -> tuple[str, list[str]]:
    """Drop English-only / overwhelmingly-English segments, keep code-mixed Hindi."""
    kept_lines: list[str] = []
    removed: list[str] = []
    for line in (text or "").split("\n"):
        kept_segments: list[str] = []
        for segment in _LINE_SPLIT_RE.split(line):
            plain = strip_english_tags(segment).strip()
            if not plain:
                continue
            devanagari, latin = _script_counts(plain)
            words = _english_word_count(plain)
            english_only = devanagari == 0 and words >= 2
            mostly_english = words >= 4 and latin > 0 and devanagari < latin * 0.15
            if english_only or mostly_english:
                removed.append(plain)
            else:
                kept_segments.append(plain)
        if kept_segments:
            kept_lines.append(" ".join(kept_segments))
    return "\n".join(kept_lines), removed


def _normalize_line(line: str) -> str:
    return re.sub(r"\s+", " ", line or "").strip()


def _looks_like_artifact(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if _PAGE_RE.match(stripped) or _BARE_NUMBER_RE.match(stripped):
        return True
    if _URL_RE.match(stripped) or _EMAIL_RE.match(stripped):
        return True
    if _COPYRIGHT_RE.search(stripped):
        return True
    if not any(ch.isalnum() for ch in stripped):
        return True
    return False


def _is_repeated_candidate(line: str, max_len: int) -> bool:
    return (
        6 <= len(line) <= max_len
        and not _looks_like_artifact(line)
        and not line.endswith(("।", "॥", "?", "!"))
    )


def detect_repeated_lines(
    texts: Iterable[str], min_docs: int = 2, max_len: int = 120
) -> set[str]:
    """Find short lines repeated across documents (running headers/footers)."""
    counts: dict[str, int] = {}
    for text in texts:
        seen = set()
        for line in (text or "").split("\n"):
            normalized = _normalize_line(line)
            if normalized in seen:
                continue
            seen.add(normalized)
            if not _is_repeated_candidate(normalized, max_len):
                continue
            counts[normalized] = counts.get(normalized, 0) + 1
    return {line for line, count in counts.items() if count >= min_docs}


def detect_local_repeated_lines(
    text: str, min_count: int = 3, max_len: int = 120
) -> set[str]:
    """Find a running header/footer repeated across pages of one PDF/document."""
    counts: dict[str, int] = {}
    for line in (text or "").split("\n"):
        normalized = _normalize_line(line)
        if not _is_repeated_candidate(normalized, max_len):
            continue
        counts[normalized] = counts.get(normalized, 0) + 1
    return {line for line, count in counts.items() if count >= min_count}


def strip_page_artifacts(
    text: str, repeated_lines: Optional[set[str]] = None
) -> tuple[str, list[str]]:
    """Remove page numbers, URL/email-only lines, copyright and repeated headers."""
    repeated = repeated_lines or set()
    kept: list[str] = []
    removed: list[str] = []
    for line in fix_line_endings(text).split("\n"):
        stripped = line.strip()
        normalized = _normalize_line(stripped)
        if stripped and (normalized in repeated or _looks_like_artifact(stripped)):
            removed.append(stripped)
            continue
        kept.append(line.rstrip())
    cleaned = "\n".join(kept)
    cleaned = re.sub(r"[ \t]+([,.;:!?।])", r"\1", cleaned)
    cleaned = re.sub(r"([(\[])[ \t]+", r"\1", cleaned)
    cleaned = re.sub(r"[ \t]+([)\]}])", r"\1", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip(), removed


def clean_text(
    text: str,
    repeated_lines: Optional[set[str]] = None,
    remove_english: bool = True,
    had_html: bool = False,
) -> CleanedText:
    """Run the full per-document cleaning sequence."""
    raw = fix_line_endings(text)
    if had_html or _HTML_TAG_RE.search(raw):
        raw = strip_html(raw)
        had_html = True

    tagged, fragments = tag_english_fragments(raw)
    if remove_english:
        without_english, removed_segments = remove_english_only_segments(tagged)
    else:
        without_english, removed_segments = strip_english_tags(tagged), []

    boilerplate = set(repeated_lines or set()) | detect_local_repeated_lines(without_english)
    without_artifacts, removed_lines = strip_page_artifacts(without_english, boilerplate)
    cleaned = normalize(strip_english_tags(without_artifacts))
    return CleanedText(
        text=cleaned,
        english_fragments=fragments,
        english_removed_segments=removed_segments,
        removed_lines=removed_lines,
        had_html=had_html,
    )


def clean_documents(
    records: Iterable[dict], remove_english: bool = True
) -> tuple[list[dict], list[dict]]:
    """Clean raw ingest records; return cleaned records and an English audit log."""
    records = [dict(record) for record in records]
    repeated = detect_repeated_lines(record.get("text", "") for record in records)
    cleaned_records: list[dict] = []
    fragments_log: list[dict] = []
    seen_texts: set[str] = set()

    for record in records:
        result = clean_text(
            record.get("text", ""),
            repeated_lines=repeated,
            remove_english=remove_english,
            had_html=record.get("kind") == "html",
        )
        if not result.text:
            continue
        if result.text in seen_texts:
            continue
        seen_texts.add(result.text)

        for fragment in result.english_fragments:
            removed = fragment.text.strip() not in result.text
            fragments_log.append({
                "doc_id": record.get("id"),
                "fragment": fragment.text,
                "words": fragment.words,
                "removed": removed,
            })

        cleaned_records.append({
            **record,
            "text": result.text,
            "cleaning": {
                "english_fragments": result.english_fragment_count,
                "english_tokens": result.english_token_count,
                "english_removed_segments": len(result.english_removed_segments),
                "removed_lines": len(result.removed_lines),
                "had_html": result.had_html,
            },
        })

    return cleaned_records, fragments_log
