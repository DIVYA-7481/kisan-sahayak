.RECIPEPREFIX = >
PY  ?= python3
VENV = backend/.venv
BIN  = $(VENV)/bin

.PHONY: setup setup-backend setup-frontend setup-ml backend frontend dev test corpus embeddings lm ner-silver ner intent retrieval dirs

setup: setup-backend setup-frontend

setup-backend:
> $(PY) -m venv $(VENV)
> $(BIN)/pip install --upgrade pip
> $(BIN)/pip install -r backend/requirements.txt

setup-frontend:
> cd frontend && npm install

setup-ml:
> $(BIN)/pip install -r backend/requirements-ml.txt

backend:
> cd backend && .venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

frontend:
> cd frontend && npm run dev

dev:
> $(MAKE) -j2 backend frontend

test:
> cd backend && .venv/bin/python -m pytest -q

corpus:
> $(PY) -m scripts.corpus build

embeddings:
> $(PY) -m scripts.embeddings

lm:
> $(PY) -m scripts.lm

ner-silver:
> $(PY) -m scripts.ner silver

ner:
> $(PY) -m scripts.ner train

intent:
> $(PY) -m scripts.intent

retrieval:
> $(PY) -m scripts.retrieval

dirs:
> mkdir -p data/raw data/cleaned data/annotated models
> touch data/raw/.gitkeep data/cleaned/.gitkeep data/annotated/.gitkeep models/.gitkeep
