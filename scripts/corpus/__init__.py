"""Hindi corpus collection and cleaning pipeline.

Run from the repository root:

    python -m scripts.corpus build
    python -m scripts.corpus check data/raw/file.txt
    python -m scripts.corpus convert input.txt output.txt

The pipeline reuses ``backend/app/nlp/hindi_text.py`` so corpus tokenization and
sentence segmentation stay identical to the runtime NLP modules.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
