"""Canonical repository paths for the corpus pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CLEANED_DIR = DATA_DIR / "cleaned"
SAMPLES_DIR = DATA_DIR / "samples"

DEFAULT_INGESTED = RAW_DIR / "ingested.jsonl"
DEFAULT_DOCS = CLEANED_DIR / "docs.jsonl"
DEFAULT_STATS = CLEANED_DIR / "stats.json"
DEFAULT_FRAGMENTS = CLEANED_DIR / "english_fragments.jsonl"
