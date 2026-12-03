"""Ingest PDF, HTML, TXT and KCC-style CSV sources into a common JSONL format."""
from __future__ import annotations

import csv
import io
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Iterable, Optional

from .cleaning import extract_html_text
from .encoding import read_text
from .metadata import (
    canonical_category,
    canonical_source,
    infer_category,
    infer_source_from_path,
    read_sidecar_meta,
    stable_id,
)

SUPPORTED_SUFFIXES = {".pdf", ".html", ".htm", ".txt", ".csv", ".tsv"}

_QUERY_KEYS = (
    "query", "querytext", "question", "questiontext", "farmerquery", "kccquery",
    "प्रश्न", "सवाल", "प्रश्नपाठ",
)
_ANSWER_KEYS = (
    "answer", "answertext", "response", "responsetext", "kccanswer", "advisory",
    "उत्तर", "जवाब", "उत्तरपाठ",
)
_TEXT_KEYS = ("text", "content", "body", "document", "सामग्री", "पाठ")
_CATEGORY_KEYS = ("category", "querycategory", "categoryname", "श्रेणी", "विषय")
_SOURCE_KEYS = ("source", "datasource", "स्रोत")
_DATE_KEYS = ("date", "querydate", "createdat", "तारीख", "दिनांक")
_CROP_KEYS = ("crop", "cropname", "फसल")
_STATE_KEYS = ("state", "statename", "राज्य")
_DISTRICT_KEYS = ("district", "districtname", "जिला")


class PdfToolMissing(RuntimeError):
    """Raised when a PDF is present but the ``pdftotext`` binary is unavailable."""


class IngestError(RuntimeError):
    """Raised when an input cannot be ingested."""


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9\u0900-\u097f]+", "", (value or "").casefold())


def _find_index(header_map: dict[str, int], keys: Iterable[str]) -> Optional[int]:
    for key in keys:
        index = header_map.get(_key(key))
        if index is not None:
            return index
    return None


def iter_source_files(root: Path) -> list[Path]:
    root = Path(root)
    if root.is_file():
        return [root] if root.suffix.casefold() in SUPPORTED_SUFFIXES else []
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.casefold() not in SUPPORTED_SUFFIXES:
            continue
        relative = path.relative_to(root)
        if any(part.startswith(".") for part in relative.parts):
            continue
        files.append(path)
    return files


def extract_pdf(path: Path) -> str:
    executable = shutil.which("pdftotext")
    if not executable:
        raise PdfToolMissing(
            "pdftotext was not found. Install Poppler and add it to PATH "
            "(Windows: https://github.com/oschwartz10612/poppler-windows/releases; "
            "Ubuntu/Debian: sudo apt install poppler-utils; macOS: brew install poppler)."
        )
    result = subprocess.run(
        [executable, "-layout", "-enc", "UTF-8", "-nopgbrk", str(path), "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or "").strip() or f"exit code {result.returncode}"
        raise IngestError(f"pdftotext failed for {path}: {detail}")
    return result.stdout


def _title_from_text(text: str, fallback: str) -> str:
    for line in (text or "").split("\n"):
        candidate = re.sub(r"\s+", " ", line).strip()
        if 3 <= len(candidate) <= 120:
            return candidate
    return fallback


def _date_from_name(path: Path) -> Optional[str]:
    match = re.search(r"(20\d{2})[-_]?(\d{2})[-_]?(\d{2})", path.stem)
    if not match:
        return None
    return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"


def _relative(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def _base_record(
    path: Path,
    root: Path,
    text: str,
    kind: str,
    title: Optional[str] = None,
    index: Optional[int] = None,
    meta_override: Optional[dict] = None,
) -> dict:
    relative = _relative(path, root)
    sidecar = read_sidecar_meta(path)
    meta = {**sidecar, **(meta_override or {})}
    source = canonical_source(meta.get("source")) or infer_source_from_path(path, root)
    category = canonical_category(meta.get("category")) or infer_category(text)
    extra_meta = {
        key: value for key, value in meta.items()
        if key not in {"id", "source", "category", "title", "url", "date"}
    }
    return {
        "id": meta.get("id") or stable_id(relative, index=index),
        "text": text,
        "source": source,
        "category": category,
        "title": meta.get("title") or title or path.stem,
        "url": meta.get("url"),
        "date": meta.get("date") or _date_from_name(path),
        "kind": kind,
        "path": relative,
        "meta": extra_meta,
    }


def _extract_txt(path: Path) -> str:
    return read_text(path).text


def _extract_html(path: Path) -> tuple[str, str]:
    decoded = read_text(path)
    text, title = extract_html_text(decoded.text)
    return text, title


def _extract_pdf(path: Path) -> str:
    return extract_pdf(path)


def _sniff_delimiter(text: str) -> str:
    sample = text[:4096]
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _csv_records(path: Path, root: Path) -> list[dict]:
    decoded = read_text(path)
    delimiter = _sniff_delimiter(decoded.text)
    rows = [
        [cell.strip() for cell in row]
        for row in csv.reader(io.StringIO(decoded.text), delimiter=delimiter)
        if any(cell.strip() for cell in row)
    ]
    if not rows:
        return []

    header = rows[0]
    header_map = {_key(name): index for index, name in enumerate(header)}
    known_keys = {
        _key(key)
        for key in (
            *_QUERY_KEYS, *_ANSWER_KEYS, *_TEXT_KEYS, *_CATEGORY_KEYS,
            *_SOURCE_KEYS, *_DATE_KEYS, *_CROP_KEYS, *_STATE_KEYS, *_DISTRICT_KEYS,
        )
    }
    has_header = any(key in known_keys for key in header_map)
    data_rows = rows[1:] if has_header else rows

    query_index = _find_index(header_map, _QUERY_KEYS) if has_header else None
    answer_index = _find_index(header_map, _ANSWER_KEYS) if has_header else None
    text_index = _find_index(header_map, _TEXT_KEYS) if has_header else None
    category_index = _find_index(header_map, _CATEGORY_KEYS) if has_header else None
    source_index = _find_index(header_map, _SOURCE_KEYS) if has_header else None
    date_index = _find_index(header_map, _DATE_KEYS) if has_header else None
    crop_index = _find_index(header_map, _CROP_KEYS) if has_header else None
    state_index = _find_index(header_map, _STATE_KEYS) if has_header else None
    district_index = _find_index(header_map, _DISTRICT_KEYS) if has_header else None

    records: list[dict] = []
    base_source = infer_source_from_path(path, root)
    for row_index, row in enumerate(data_rows, start=1):
        def value(index: Optional[int]) -> str:
            if index is None or index >= len(row):
                return ""
            return row[index].strip()

        query = value(query_index)
        answer = value(answer_index)
        if query or answer:
            text = " ".join(part for part in (query, answer) if part)
        elif text_index is not None:
            text = value(text_index)
        else:
            text = " ".join(cell for cell in row if cell)
        if len(text.strip()) < 2:
            continue

        category = canonical_category(value(category_index)) or infer_category(text)
        source = canonical_source(value(source_index)) or base_source
        row_meta = {
            key: value(index)
            for key, index in (
                ("crop", crop_index), ("state", state_index), ("district", district_index),
            )
            if value(index)
        }
        records.append(_base_record(
            path,
            root,
            text=text,
            kind="csv",
            title=query[:100] or f"{path.stem} row {row_index}",
            index=row_index,
            meta_override={
                "source": source,
                "category": category,
                "date": value(date_index) or _date_from_name(path),
                **row_meta,
            },
        ))
    return records


def ingest_path(
    root: Path,
    source: Optional[str] = None,
    category: Optional[str] = None,
) -> list[dict]:
    """Ingest one file or a directory tree; returns deduplicated raw records."""
    root = Path(root)
    files = iter_source_files(root)
    if not files:
        raise IngestError(f"no supported files found under {root} (expected {', '.join(sorted(SUPPORTED_SUFFIXES))})")

    records: list[dict] = []
    seen: set[str] = set()
    for path in files:
        suffix = path.suffix.casefold()
        try:
            if suffix == ".pdf":
                text = _extract_pdf(path)
                batch = [_base_record(path, root, text, "pdf", title=_title_from_text(text, path.stem))]
            elif suffix in {".html", ".htm"}:
                text, title = _extract_html(path)
                batch = [_base_record(path, root, text, "html", title=title or _title_from_text(text, path.stem))]
            elif suffix in {".csv", ".tsv"}:
                batch = _csv_records(path, root)
            else:
                text = _extract_txt(path)
                batch = [_base_record(path, root, text, "txt", title=_title_from_text(text, path.stem))]
        except PdfToolMissing as exc:
            raise PdfToolMissing(f"{exc} (while reading {path})") from exc
        except IngestError:
            raise
        except Exception as exc:  # noqa: BLE001 - add file context for the CLI
            raise IngestError(f"could not ingest {path}: {exc}") from exc

        for record in batch:
            text = re.sub(r"\s+", " ", record.get("text", "")).strip()
            if not text:
                continue
            fingerprint = text.casefold()
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            if source:
                record["source"] = canonical_source(source) or source
            if category:
                record["category"] = canonical_category(category) or category
            records.append(record)

    if not records:
        raise IngestError(f"no non-empty documents found under {root}")
    return records


def write_jsonl(path: Path, records: Iterable[dict]) -> int:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
    return count


def read_jsonl(path: Path) -> list[dict]:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"JSONL file not found: {path}")
    records = []
    with path.open("r", encoding="utf-8-sig") as handle:
        for line_number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
            if isinstance(payload, dict):
                records.append(payload)
    return records
