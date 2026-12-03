"""Encoding detection, UTF-8 conversion and line-ending repair.

The pipeline is deliberately standard-library only. ``pdftotext`` (Poppler) is the
one external binary, and it is only needed when a PDF is actually ingested.
"""
from __future__ import annotations

import codecs
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


class EncodingError(ValueError):
    """Raised when bytes cannot be decoded with the requested encoding."""


@dataclass
class DecodedText:
    text: str
    encoding: str
    bom: bool
    path: Optional[Path] = None


_BOMS = (
    (codecs.BOM_UTF32_LE, "utf-32"),
    (codecs.BOM_UTF32_BE, "utf-32"),
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)


def _devanagari_ratio(text: str) -> float:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0
    dev = sum(1 for ch in letters if "\u0900" <= ch <= "\u097f")
    return dev / len(letters)


def decode_bytes(data: bytes, from_encoding: Optional[str] = None) -> DecodedText:
    """Decode bytes, preferring BOMs, strict UTF-8, then Windows-1252/Latin-1."""
    if from_encoding:
        try:
            text = data.decode(from_encoding)
        except (LookupError, UnicodeDecodeError) as exc:
            raise EncodingError(f"cannot decode as {from_encoding}: {exc}") from exc
        return DecodedText(text=text, encoding=from_encoding, bom=data.startswith(codecs.BOM_UTF8))

    for bom, encoding in _BOMS:
        if data.startswith(bom):
            try:
                return DecodedText(text=data.decode(encoding), encoding=encoding, bom=True)
            except UnicodeDecodeError as exc:
                raise EncodingError(f"invalid {encoding} byte sequence: {exc}") from exc

    try:
        return DecodedText(text=data.decode("utf-8"), encoding="utf-8", bom=False)
    except UnicodeDecodeError:
        pass

    # UTF-16 without a BOM is rare but appears in spreadsheet exports.
    if b"\x00" in data:
        for encoding in ("utf-16-le", "utf-16-be"):
            try:
                text = data.decode(encoding)
            except UnicodeDecodeError:
                continue
            if _devanagari_ratio(text) >= 0.05:
                return DecodedText(text=text, encoding=encoding, bom=False)

    try:
        return DecodedText(text=data.decode("cp1252"), encoding="cp1252", bom=False)
    except UnicodeDecodeError:
        return DecodedText(text=data.decode("latin-1"), encoding="latin-1", bom=False)


def fix_line_endings(text: str) -> str:
    """Normalize CRLF/CR to LF and turn PDF form feeds into line breaks."""
    return (text or "").replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n")


def read_text(path: Path, from_encoding: Optional[str] = None) -> DecodedText:
    path = Path(path)
    decoded = decode_bytes(path.read_bytes(), from_encoding=from_encoding)
    decoded.path = path
    decoded.text = fix_line_endings(decoded.text)
    return decoded


def write_utf8(path: Path, text: str) -> None:
    """Write UTF-8 without a BOM and with LF line endings."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(fix_line_endings(text))


def check_file(path: Path, from_encoding: Optional[str] = None) -> dict:
    """Return a JSON-friendly encoding health report for one file."""
    path = Path(path)
    data = path.read_bytes()
    decoded = decode_bytes(data, from_encoding=from_encoding)
    text = fix_line_endings(decoded.text)
    crlf_lines = data.count(b"\r\n")
    lf_lines = max(0, data.count(b"\n") - crlf_lines)
    cr_only = max(0, data.count(b"\r") - crlf_lines)
    try:
        data.decode("utf-8")
        valid_utf8 = True
    except UnicodeDecodeError:
        valid_utf8 = False
    return {
        "path": str(path),
        "bytes": len(data),
        "encoding": decoded.encoding,
        "bom": decoded.bom,
        "valid_utf8": valid_utf8,
        "crlf_lines": crlf_lines,
        "lf_lines": lf_lines,
        "cr_only_lines": cr_only,
        "nul_bytes": data.count(b"\x00"),
        "replacement_chars": text.count("\ufffd"),
        "devanagari_chars": sum(1 for ch in text if "\u0900" <= ch <= "\u097f"),
        "characters": len(text),
    }


def convert_file(src: Path, dst: Path, from_encoding: Optional[str] = None) -> dict:
    """Iconv-style conversion: decode ``src`` and write clean UTF-8/LF to ``dst``."""
    decoded = read_text(src, from_encoding=from_encoding)
    write_utf8(dst, decoded.text)
    return {
        "src": str(src),
        "dst": str(dst),
        "source_encoding": decoded.encoding,
        "bom_removed": decoded.bom,
        "characters": len(decoded.text),
        "output_encoding": "utf-8",
        "output_newlines": "LF",
    }
