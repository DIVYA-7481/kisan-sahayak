.RECIPEPREFIX = >
PY  ?= python3
VENV = backend/.venv
BIN  = $(VENV)/bin

.PHONY: setup setup-backend setup-frontend setup-lite setup-ml backend frontend dev test corpus embeddings lm lm-corpus train-lm-big \
        ner-silver ner intent retrieval dirs train-lite train-full demo-check \
        docker-build docker-up docker-down docker-train-lite

setup: setup-backend setup-frontend

setup-backend:
> $(PY) -m venv $(VENV)
> $(BIN)/pip install --upgrade pip
> $(BIN)/pip install -r backend/requirements.txt

setup-frontend:
> cd frontend && npm install

setup-lite:
> $(BIN)/pip install -r backend/requirements-lite.txt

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

# --- Module 13: one-shot training, demo preflight and Docker ---------------------------------------

# Every artifact that needs only scikit-learn/gensim/crfsuite (about a minute on a laptop CPU).
train-lite:
> $(PY) -m scripts.corpus build
> $(PY) -m scripts.embeddings --dim 100 --window 5 --min-count 1 --epochs 30
> $(PY) -m scripts.lm --no-neural
> $(PY) -m scripts.ner silver
> $(PY) -m scripts.ner train --no-transformer --annotations data/annotated/silver/ner_annotations.jsonl
> $(PY) -m scripts.intent --no-transformer
> $(PY) -m scripts.retrieval --lexical-only

# Adds the LSTM, MuRIL NER/intent, e5 + FAISS and the reranker (~2 GB of downloads, ~15 min on CPU).
train-full:
> $(PY) -m scripts.corpus build
> $(PY) -m scripts.embeddings --dim 100 --window 5 --min-count 1 --epochs 30
> $(PY) -m scripts.lm
> $(PY) -m scripts.ner silver
> $(PY) -m scripts.ner train --annotations data/annotated/silver/ner_annotations.jsonl
> $(PY) -m scripts.intent
> $(PY) -m scripts.retrieval

# Larger LM/embedding corpus: samples + ~90 Hindi Wikipedia farming articles (~60k tokens, network).
# Only the language models and embeddings use it; retrieval, NER and the corpus dashboard keep docs.jsonl.
lm-corpus:
> $(PY) -m scripts.corpus.fetch_wikipedia
> $(PY) -m scripts.corpus build --input data/raw-input --raw data/raw/wiki_ingested.jsonl --docs data/cleaned/wiki_docs.jsonl --stats data/cleaned/wiki_stats.json --fragments data/cleaned/wiki_fragments.jsonl
> cat data/cleaned/docs.jsonl data/cleaned/wiki_docs.jsonl > data/cleaned/lm_docs.jsonl

train-lm-big: lm-corpus
> $(PY) -m scripts.embeddings --docs data/cleaned/lm_docs.jsonl --dim 100 --window 5 --min-count 2 --epochs 20
> $(PY) -m scripts.lm --docs data/cleaned/lm_docs.jsonl

API_BASE ?= http://127.0.0.1:8000/api/v1
demo-check:
> $(PY) scripts/demo_check.py --base $(API_BASE)

docker-build:
> docker compose build

docker-up:
> docker compose up -d --build

docker-down:
> docker compose down

TRAIN_LITE = python -m scripts.corpus build \
  && python -m scripts.embeddings --dim 100 --window 5 --min-count 1 --epochs 30 \
  && python -m scripts.lm --no-neural \
  && python -m scripts.ner silver \
  && python -m scripts.ner train --no-transformer --annotations data/annotated/silver/ner_annotations.jsonl \
  && python -m scripts.intent --no-transformer \
  && python -m scripts.retrieval --lexical-only

docker-train-lite:
> docker compose run --rm -w /app backend sh -c "$(TRAIN_LITE)"
