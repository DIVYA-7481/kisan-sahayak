"""Prefetch real Agmarknet mandi prices from data.gov.in into data/mandi/cache.csv."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
