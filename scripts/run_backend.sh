#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../backend"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
exec python -m uvicorn app.main:app --reload --host 127.0.0.1 --port "${PORT:-8000}"
