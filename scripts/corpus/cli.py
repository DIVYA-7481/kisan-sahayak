"""Command-line entry point for the Hindi corpus pipeline."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cleaning import clean_documents
from .encoding import check_file, convert_file
from .ingest import IngestError, PdfToolMissing, ingest_path, read_jsonl, write_jsonl
from .paths import (
    DEFAULT_DOCS,
    DEFAULT_FRAGMENTS,
    DEFAULT_INGESTED,
    DEFAULT_STATS,
    SAMPLES_DIR,
)
from .stats import compute_stats, write_stats


def _utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _print_summary(payload: dict, docs_path: Path, stats_path: Path) -> None:
    coverage = ", ".join(
        f"{int(item['target'] * 100)}%={item['types']}" for item in payload["coverage_curve"]
    )
    print(
        f"Stats: {payload['num_docs']} docs, {payload['num_sentences']} sentences, "
        f"{payload['num_tokens']} tokens, {payload['vocab_size']} types, "
        f"TTR={payload['type_token_ratio']:.4f}"
    )
    print(f"Coverage (types needed): {coverage}")
    print(f"Docs:  {docs_path}")
    print(f"Stats: {stats_path}")


def cmd_build(args: argparse.Namespace) -> int:
    records = ingest_path(args.input, source=args.source, category=args.category)
    write_jsonl(args.raw, records)
    cleaned, fragments = clean_documents(records, remove_english=not args.keep_english)
    write_jsonl(args.docs, cleaned)
    write_jsonl(args.fragments, fragments)
    payload = compute_stats(cleaned, top_n=args.top_n, ngram=args.ngram)
    write_stats(payload, args.stats)
    print(f"Ingested {len(records)} documents from {args.input}")
    print(
        f"Cleaned {len(cleaned)} documents; English fragments logged: {len(fragments)} "
        f"(removed segments: {payload['cleaning']['english_removed_segments']})"
    )
    _print_summary(payload, args.docs, args.stats)
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    records = ingest_path(args.input, source=args.source, category=args.category)
    count = write_jsonl(args.out, records)
    sources = sorted({record["source"] for record in records})
    categories = sorted({record["category"] for record in records})
    print(f"Ingested {count} documents from {args.input}")
    print(f"Sources: {', '.join(sources)}")
    print(f"Categories: {', '.join(categories)}")
    print(f"Raw JSONL: {args.out}")
    return 0


def cmd_clean(args: argparse.Namespace) -> int:
    records = read_jsonl(args.input)
    cleaned, fragments = clean_documents(records, remove_english=not args.keep_english)
    write_jsonl(args.docs, cleaned)
    write_jsonl(args.fragments, fragments)
    removed_segments = sum((record.get("cleaning") or {}).get("english_removed_segments", 0) for record in cleaned)
    removed_lines = sum((record.get("cleaning") or {}).get("removed_lines", 0) for record in cleaned)
    print(f"Cleaned {len(cleaned)} of {len(records)} documents")
    print(f"English fragments: {len(fragments)}; removed segments: {removed_segments}; removed lines: {removed_lines}")
    print(f"Docs: {args.docs}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    docs = read_jsonl(args.docs)
    payload = compute_stats(docs, top_n=args.top_n, ngram=args.ngram)
    write_stats(payload, args.out)
    _print_summary(payload, args.docs, args.out)
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    reports = [check_file(path, from_encoding=args.from_encoding) for path in args.paths]
    for report in reports:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_convert(args: argparse.Namespace) -> int:
    report = convert_file(args.src, args.dst, from_encoding=args.from_encoding)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.corpus",
        description="Collect, clean and analyze a Hindi agricultural corpus.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="ingest + clean + stats in one command")
    build.add_argument("--input", type=Path, default=SAMPLES_DIR, help="file or directory (default: data/samples)")
    build.add_argument("--raw", type=Path, default=DEFAULT_INGESTED, help="raw JSONL output")
    build.add_argument("--docs", type=Path, default=DEFAULT_DOCS, help="cleaned docs JSONL output")
    build.add_argument("--stats", type=Path, default=DEFAULT_STATS, help="stats.json output")
    build.add_argument("--fragments", type=Path, default=DEFAULT_FRAGMENTS, help="English fragment audit JSONL")
    build.add_argument("--source", help="override the source for every document")
    build.add_argument("--category", help="override the category for every document")
    build.add_argument("--top-n", type=int, default=20, help="top token/ngram list size (default: 20)")
    build.add_argument("--ngram", type=int, choices=(2, 3), default=2, help="default n-gram size (default: 2)")
    build.add_argument("--keep-english", action="store_true", help="keep English-only boilerplate")
    build.set_defaults(func=cmd_build)

    ingest = sub.add_parser("ingest", help="convert PDF/HTML/TXT/CSV into raw JSONL")
    ingest.add_argument("--input", type=Path, default=SAMPLES_DIR, help="file or directory")
    ingest.add_argument("--out", type=Path, default=DEFAULT_INGESTED, help="raw JSONL output")
    ingest.add_argument("--source", help="override the source")
    ingest.add_argument("--category", help="override the category")
    ingest.set_defaults(func=cmd_ingest)

    clean = sub.add_parser("clean", help="clean a raw JSONL file")
    clean.add_argument("--input", type=Path, default=DEFAULT_INGESTED, help="raw JSONL input")
    clean.add_argument("--docs", type=Path, default=DEFAULT_DOCS, help="cleaned docs JSONL output")
    clean.add_argument("--fragments", type=Path, default=DEFAULT_FRAGMENTS, help="English fragment audit JSONL")
    clean.add_argument("--keep-english", action="store_true", help="keep English-only boilerplate")
    clean.set_defaults(func=cmd_clean)

    stats = sub.add_parser("stats", help="compute stats.json from cleaned docs")
    stats.add_argument("--docs", type=Path, default=DEFAULT_DOCS, help="cleaned docs JSONL")
    stats.add_argument("--out", type=Path, default=DEFAULT_STATS, help="stats.json output")
    stats.add_argument("--top-n", type=int, default=20, help="top token/ngram list size")
    stats.add_argument("--ngram", type=int, choices=(2, 3), default=2, help="default n-gram size")
    stats.set_defaults(func=cmd_stats)

    check = sub.add_parser("check", help="report encoding and line-ending health")
    check.add_argument("paths", nargs="+", type=Path, help="files to inspect")
    check.add_argument("--from-encoding", help="force a source encoding")
    check.set_defaults(func=cmd_check)

    convert = sub.add_parser("convert", help="convert a file to UTF-8 with LF endings")
    convert.add_argument("src", type=Path)
    convert.add_argument("dst", type=Path)
    convert.add_argument("--from-encoding", help="force a source encoding")
    convert.set_defaults(func=cmd_convert)

    return parser


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (PdfToolMissing, IngestError, FileNotFoundError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
