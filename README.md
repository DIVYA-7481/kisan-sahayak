# Kisan Sahayak (किसान सहायक)

A Hindi agricultural advisory assistant: a farmer asks a question in Hindi, Hinglish or code-mixed Hindi
("टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?") and gets a short Hindi answer with its source, the
entities it recognised, follow-up suggestions and a pesticide safety note. A nine-page React dashboard shows every
NLP stage behind that answer: corpus analysis, embeddings, language models, NER, intent, retrieval, the chatbot,
mandi/scheme/summarizer services and an evaluation report.

```
query ─► normalize/tokenize ─► intent (TF-IDF+LR | MuRIL) ─► NER (CRF | MuRIL, gazetteer fallback)
      ─► route ─┬─ disease/weather/general ─► retrieval (TF-IDF | e5+FAISS | +cross-encoder) ─► TextRank
                ├─ price  ─► mandi prices (data.gov.in ─► cache ─► sample CSV)
                └─ scheme ─► scheme search
      ─► Hindi reply + sources + entities + follow-ups + safety note   (low confidence ─► "ask your KVK")
```

Stack: FastAPI + pydantic v2 (Python 3.10+), React 18 + Vite + Tailwind + Recharts (Node 18+), scikit-learn,
gensim, sklearn-crfsuite, PyTorch + transformers + FAISS (optional).

> **Not agronomic advice.** The tracked corpus, Q&A seed and scheme summaries are small, hand-written or
> illustrative. Mock responses are labelled "(नमूना)", sample mandi prices are labelled `data_mode: sample`.

---

## Contents

1. [Quick start with Docker](#1-quick-start-with-docker)
2. [Local setup](#2-local-setup)
3. [Data and model downloads](#3-data-and-model-downloads)
4. [Training commands](#4-training-commands)
5. [Configuration](#5-configuration)
6. [Demo](#6-demo)
7. [Tests and checks](#7-tests-and-checks)
8. [API conventions](#8-api-conventions)
9. [Screenshots checklist](#9-screenshots-checklist)
10. [Modules](#10-modules)
11. [Troubleshooting](#11-troubleshooting)
12. [Project layout](#12-project-layout)

---

## 1. Quick start with Docker

Needs Docker Desktop (or Docker Engine + Compose v2.24+). From the repository root:

```bash
docker compose up -d --build        # dashboard http://localhost:8080, API docs http://localhost:8000/docs
make docker-train-lite              # or the docker compose run command below; ~1 minute on a laptop CPU
docker compose restart backend      # optional: re-run the startup warm-up on the new models
python scripts/demo_check.py --base http://localhost:8080/api/v1
```

Without `make` (e.g. plain Windows), train with:

```bash
docker compose run --rm -w /app backend sh -c "python -m scripts.corpus build && python -m scripts.embeddings --dim 100 --window 5 --min-count 1 --epochs 30 && python -m scripts.lm --no-neural && python -m scripts.ner silver && python -m scripts.ner train --no-transformer --annotations data/annotated/silver/ner_annotations.jsonl && python -m scripts.intent --no-transformer && python -m scripts.retrieval --lexical-only"
```

What you get:

| Service | Image | Port | Notes |
| --- | --- | --- | --- |
| `frontend` | nginx serving the Vite build (~75 MB) | 8080 | proxies `/api`, `/docs` to the backend, so the browser sees one origin |
| `backend` | `python:3.11-slim` + uvicorn (~740 MB lite) | 8000 | runs as uid 1000, healthcheck on `/api/v1/health` |

- `./data` and `./models` are mounted into the backend, so artifacts trained in the container appear on the host
  and vice versa. A named volume `hf-cache` keeps Hugging Face downloads between rebuilds.
- Compose defaults to **real mode** (`USE_MOCK=false`) with `WARM_MODELS=true`. Modules without artifacts return a
  503 with the command that builds them, and the chat degrades (MuRIL → TF-IDF, CRF → gazetteer, dense → TF-IDF)
  instead of failing. Set `USE_MOCK=true docker compose up -d` for a dashboard that works with no training at all.
- Image size is chosen with the `ML` build argument:

  | `ML=` | Adds | Serves for real |
  | --- | --- | --- |
  | `none` | FastAPI only | mock mode, `/corpus/analyze`, NER annotation tool |
  | `lite` (default) | numpy, scikit-learn, gensim, sklearn-crfsuite | everything on the TF-IDF / CRF / n-gram / Word2Vec path, incl. the full chat |
  | `full` | CPU-only PyTorch, transformers, sentencepiece, faiss-cpu (~2.5 GB) | + LSTM LM, MuRIL NER/intent, e5 + FAISS, reranker, embedding summarizer |

  ```bash
  ML=full docker compose up -d --build
  # then train with the "Full" commands from section 4, e.g.:
  docker compose run --rm -w /app backend python -m scripts.retrieval
  ```
- On Linux, if the container cannot write `./models`, run `sudo chown -R 1000:1000 data models` once.

### Single-service deployment (Render or any Python host)

With `SERVE_FRONTEND=true` the API also serves the built dashboard from `frontend/dist` on the same origin (client
routes like `/chat` fall back to `index.html`; `/api/*`, `/docs` and `/openapi.json` are unaffected). One service,
one URL, no CORS. Render settings (Python 3 web service, Root Directory empty):

- **Build command**
  ```
  pip install -r backend/requirements.txt -r backend/requirements-lite.txt && python -m scripts.corpus build && python -m scripts.lm --no-neural && python -m scripts.ner silver && python -m scripts.ner train --no-transformer --annotations data/annotated/silver/ner_annotations.jsonl && python -m scripts.intent --no-transformer && python -m scripts.retrieval --lexical-only && cd frontend && npm ci && npm run build
  ```
- **Start command** `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Environment** `SERVE_FRONTEND=true`, `USE_MOCK=false`, `USE_MOCK_EMBEDDINGS=true`, `WARM_MODELS=true`,
  `PYTHON_VERSION=3.11.11`, optionally `DATA_GOV_API_KEY`. Health check path `/api/v1/health`.
- Embeddings stay on mock data there because the FastText n-gram matrix is 800 MB (too big for a 512 MB
  instance). Render's disk is temporary: saved NER annotations and the mandi cache are lost on redeploy.

## 2. Local setup

Prerequisites: Python 3.10+ (3.11-3.13 tested), Node 18+ (20 recommended), optionally `make` and Poppler's
`pdftotext` (only for PDF ingestion).

**Linux / macOS**

```bash
make dirs setup            # backend/.venv with the core API + frontend/node_modules
make setup-lite            # optional: scikit-learn, gensim, crfsuite (needed for real mode)
make setup-ml              # optional: + torch, transformers, faiss (large)
make test
make dev                   # backend http://127.0.0.1:8000, dashboard http://localhost:5173
```

**Windows (PowerShell)**, two terminals:

```powershell
.\scripts\run_backend.ps1          # creates backend\.venv, installs requirements.txt, starts uvicorn :8000
.\scripts\run_frontend.ps1         # npm install (first run) + Vite :5173
# optional ML extras:
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-lite.txt
```

Training scripts run from the **repository root** (`python -m scripts.<module>`); uvicorn and pytest run from
`backend/`. Copy `.env.example` to `.env` to change settings (section 5).

**Windows, real mode with every model (local demo setup).** Without a `.env`, the backend starts in **mock mode**
(the default), and the dashboard shows hard-coded sample numbers with a "mock" badge. For the real models:

```powershell
python -m venv backend\.venv
$py = "backend\.venv\Scripts\python.exe"
& $py -m pip install -r backend\requirements.txt -r backend\requirements-lite.txt
& $py -m pip install torch --index-url https://download.pytorch.org/whl/cpu     # CPU-only, much smaller
& $py -m pip install -r backend\requirements-ml.txt
# train everything (~3 GB of model downloads the first time, ~20-30 min on CPU)
& $py -m scripts.corpus build
# larger LM/embedding corpus: ~90 Hindi Wikipedia farming articles (~70k tokens, needs internet, ~5 min)
& $py -m scripts.corpus.fetch_wikipedia
& $py -m scripts.corpus build --input data/raw-input --raw data/raw/wiki_ingested.jsonl --docs data/cleaned/wiki_docs.jsonl --stats data/cleaned/wiki_stats.json --fragments data/cleaned/wiki_fragments.jsonl
& $py -c "from pathlib import Path as P; d = P('data/cleaned'); (d / 'lm_docs.jsonl').write_bytes((d / 'docs.jsonl').read_bytes() + (d / 'wiki_docs.jsonl').read_bytes())"
& $py -m scripts.embeddings --docs data/cleaned/lm_docs.jsonl --dim 100 --window 5 --min-count 2 --epochs 20
& $py -m scripts.lm --docs data/cleaned/lm_docs.jsonl
& $py -m scripts.ner silver
& $py -m scripts.ner train --annotations data/annotated/silver/ner_annotations.jsonl
& $py -m scripts.intent
& $py -m scripts.retrieval
Copy-Item .env.example .env     # then set USE_MOCK=false and WARM_MODELS=true in .env
.\scripts\run_backend.ps1       # reuses backend\.venv; the sidebar should say "Real mode"
.\scripts\run_frontend.ps1
```

Tested on Python 3.13 with torch 2.15 (CPU), transformers 5.27, faiss 1.16, gensim 4.4 and scikit-learn 1.10.

## 3. Data and model downloads

Nothing has to be downloaded to run the demo on the lite path. What is in the repository and what is fetched:

| What | Where | Tracked? | How to get it |
| --- | --- | --- | --- |
| Sample Hindi corpus (10 docs: KVK, ICAR, Agmarknet CSV, PIB HTML, Wikipedia) | `data/samples/` | yes | included |
| Gazetteer, ~330 terms | `data/gazetteer/agri_gazetteer.tsv` | yes | included |
| Intent seed, 200 queries | `data/intents/intent_seed.tsv` | yes | included |
| KCC-style Q&A seed (105) + 52 retrieval eval questions | `data/retrieval/` | yes | included (hand-written, not real KCC data) |
| Schemes (9) and sample mandi prices | `data/schemes/`, `data/mandi/sample_prices.csv` | yes | included (illustrative) |
| Cleaned corpus, stats, KB | `data/cleaned/` | no | `python -m scripts.corpus build`, `python -m scripts.retrieval` |
| Trained models | `models/` | no | section 4 |
| `google/muril-base-cased` (~950 MB) | HF cache | no | downloaded by `scripts.ner` / `scripts.intent` (full path) |
| `intfloat/multilingual-e5-small` (~470 MB) | HF cache | no | downloaded by `scripts.retrieval` |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (~470 MB) | HF cache | no | downloaded by `scripts.retrieval` |
| Live mandi prices | data.gov.in (Agmarknet) | no | free API key → `DATA_GOV_API_KEY` in `.env`, then `python -m scripts.mandi` (~5 min) saves the last 14 days of real prices for all 9 crops and every state into `data/mandi/cache.csv`; re-run on the morning of a demo |
| Hindi Wikipedia farming articles (~90, CC BY-SA 4.0) | `data/raw-input/wikipedia/` | no | `make lm-corpus` (`python -m scripts.corpus.fetch_wikipedia`, then build + merge into `data/cleaned/lm_docs.jsonl`) |

**Your own corpus.** Put files under `data/raw-input/<SOURCE>/...` (PDF, HTML, TXT or KCC-style CSV; the first
directory name becomes the source label) and run `python -m scripts.corpus build --input data/raw-input`. Source
links, licensing notes and metadata rules are in [`scripts/corpus/README.md`](scripts/corpus/README.md). Rebuild the
downstream models afterwards.

**Pre-downloading transformer models** (do this on good Wi-Fi before a demo, then run offline):

```bash
python -c "from huggingface_hub import snapshot_download as d; [d(m) for m in ['google/muril-base-cased','intfloat/multilingual-e5-small','cross-encoder/mmarco-mMiniLMv2-L12-H384-v1']]"
export HF_HUB_OFFLINE=1     # PowerShell: $env:HF_HUB_OFFLINE = "1"
```

## 4. Training commands

All commands run from the repository root and write to `data/` and `models/` (both git-ignored). Each module's API
reads its artifacts at request time and picks up a retrain without a restart (files are cached by mtime).

| Step | Lite (scikit-learn only) | Full (adds transformers) | Time (CPU) | Output |
| --- | --- | --- | --- | --- |
| Corpus | `python -m scripts.corpus build` | same | seconds | `data/cleaned/{docs.jsonl,stats.json}` |
| Embeddings | `python -m scripts.embeddings --dim 100 --window 5 --min-count 1 --epochs 30` | same | seconds | `models/{word2vec,fasttext}.model` |
| Language models | `python -m scripts.lm --no-neural` | `python -m scripts.lm` | s / ~1 min | `models/lm/` |
| LM + embeddings on the larger corpus | `make lm-corpus`, then add `--docs data/cleaned/lm_docs.jsonl` to the two rows above | `make train-lm-big` | ~5 min fetch, ~3 min train | `data/cleaned/lm_docs.jsonl`, `models/` |
| NER labels | `python -m scripts.ner silver` (or annotate on `/ner`) | same | seconds | `data/annotated/` |
| NER models | `python -m scripts.ner train --no-transformer --annotations data/annotated/silver/ner_annotations.jsonl` | drop `--no-transformer` | s / ~5 min | `models/ner/` |
| Intent | `python -m scripts.intent --no-transformer` | `python -m scripts.intent` | s / ~8 min | `models/intent/` |
| Retrieval | `python -m scripts.retrieval --lexical-only` | `python -m scripts.retrieval` | s / ~2 min | `data/cleaned/kb.jsonl`, `models/retrieval/` |

Shortcuts: `make train-lite`, `make train-full`, `make docker-train-lite`. Useful flags: `--smoothing addk` (LM),
`--transformer-model ai4bharat/indic-bert` (NER/intent), `--encoder` / `--reranker` (retrieval). Each script prints
its metrics and a warning about the small, hand-written data.

Reference numbers on the tracked data (lite): intent TF-IDF accuracy 0.750 (5-fold CV 0.760 ± 0.066); retrieval
TF-IDF Recall@1 0.615, MRR 0.692; 4-gram test perplexity 10.78; NER CRF F1 1.00 on silver labels (circular, see
the warning). Full-path numbers are in `PROJECT_STATE.md`.

Language models on the larger corpus (`make train-lm-big`: samples + 90 Wikipedia articles, 70,247 tokens, split
3,406/426/426 sentences, vocabulary 3,457, test OOV 11.1%): test perplexity unigram 335.9, bigram 107.1, trigram
100.9, 4-gram 102.9, LSTM 106.9 (4-gram train perplexity 3.8, so the higher orders overfit). These are higher than
the sample-corpus numbers because the test set is real held-out text over a 44× larger vocabulary, not 6 sentences.

## 5. Configuration

Settings come from environment variables or the repo-root `.env` (see `.env.example`).

| Variable | Default | Meaning |
| --- | --- | --- |
| `USE_MOCK` | `true` locally, `false` in compose | serve `backend/mock/` responses for every module |
| `USE_MOCK_<MODULE>` | unset | per-module override: CORPUS, EMBEDDINGS, LM, NER, INTENT, RETRIEVAL, CHAT, MANDI, SCHEMES, SUMMARIZE, EVALUATION |
| `WARM_MODELS` | `false` locally, `true` in compose | at startup, answer the demo query and load the LM and embedding models so first requests are fast |
| `DATA_GOV_API_KEY` | unset | live Agmarknet prices; without it the mandi module serves cache/sample data and says so |
| `MAX_REQUEST_BYTES` | `8388608` | larger bodies get `413 REQUEST_TOO_LARGE` |
| `CORS_ORIGINS` | `http://localhost:5173,...` | comma-separated origins for a separately hosted frontend |
| `DATA_DIR`, `MODEL_DIR` | `./data`, `./models` | artifact locations |
| `LOG_LEVEL` | `INFO` | level of the app's `kisan.*` loggers |
| `VITE_API_BASE` (frontend) | `/api/v1` | API base URL baked into the build; the Vite dev server proxies `/api` to :8000 |

## 6. Demo

- **Script for the judges:** [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md), a 2-minute walkthrough built around the
  tomato-leaf query, with a pre-flight checklist and backup plans.
- **Pre-flight:** `python scripts/demo_check.py` (or `--base http://localhost:8080/api/v1` for Docker) calls the
  running API with the demo flow and prints PASS/FAIL for route, intent, entities, source, safety note, latency,
  mandi and evaluation. Exit code 0 means ready.
- **No training at all?** `USE_MOCK=true` gives every page realistic, clearly labelled sample data.

## 7. Tests and checks

```bash
cd backend && python -m pytest -q        # 318 passed, 17 skipped (skips need gensim/torch/crfsuite/faiss), 1 xfail
cd frontend && npm run typecheck && npm run build
```

Tests never need a download or a trained model: they train tiny models in temp dirs and stub the transformers.
Coverage highlights: `test_tokenization.py` and `test_segmentation.py` (Hindi normalization, abbreviations,
decimals, code-mixing, offsets, no characters lost), `test_intent.py` and `test_retrieval.py` (training, the demo
query, script styles, validation, ranking invariants, the Hinglish fallback safety property),
`test_api_errors.py` (error envelope, 413, 500 handling, input hygiene, warm-up), `test_api_contracts.py` (every
endpoint in mock mode). The one `xfail` is the open URL-tokenization TODO; it flips to a failure once fixed.

## 8. API conventions

Base URL `/api/v1`; interactive docs at `/docs`; full contract in [`docs/API.md`](docs/API.md).

- All endpoints are `POST` JSON except `GET /health` and `GET /mandi/options`. Endpoints whose fields are all
  optional (`/corpus/stats`, `/lm/perplexity`, `/*/metrics`, `/ner/sentences`, `/ner/annotations`,
  `/evaluation/summary`) also accept an empty body.
- Every response carries `"mock": true|false`.
- Free-text fields are whitespace-stripped, have control/zero-width/bidi characters removed and must contain at
  least one letter or digit; otherwise the request is rejected with 422 before any model runs.
- Errors:
  - `422` request validation: `{"detail": [{"loc": ["body","text"], "msg": "...", "type": "..."}]}`
  - every other error: `{"detail": {"code": "UPPER_SNAKE", "message": "...", ...}}`, e.g. `404 MANDI_CROP_UNKNOWN`,
    `422 INVALID_INPUT`, `413 REQUEST_TOO_LARGE`, `503 INTENT_NOT_TRAINED`, `501 NOT_IMPLEMENTED`,
    `500 INTERNAL_ERROR` (details only in the server log).
  - The frontend's `ApiError` exposes `status`, `code` and `message`.

## 9. Screenshots checklist

Capture these for the report/slides (1440 px wide, light theme unless noted; Hindi UI first, then English via the
top-bar toggle). Use real mode after `make train-lite` so numbers are measured, and make sure no mock badge is
visible unless the shot is meant to show mock mode.

- [ ] **Chat, demo query**: the tomato-leaf answer with entity chips (टमाटर / पत्तियों / काले धब्बे), KVK source badge,
      safety note and follow-up chips.
- [ ] **Chat, "How I got this answer" expanded**: route, intent + answer confidence bars with the 0.5 threshold, the
      retrieved passages with highlighted words, the pipeline trace with per-stage latency.
- [ ] **Chat, fallback**: an off-topic or Hinglish question showing the "please contact your KVK" reply.
- [ ] **Services → Mandi** opened from the "टमाटर का मंडी भाव देखें" chip: `data_mode` banner, min/max/modal tiles,
      trend chart.
- [ ] **Services → Schemes**: PMFBY card for "फसल बीमा"; **Summarizer**: length bars and sentence scores.
- [ ] **Corpus**: stat tiles, Zipf chart, coverage chart and the Observations panel.
- [ ] **Embeddings**: dual neighbour tables for टमाटर and the PCA scatter (keep the small-corpus warning visible).
- [ ] **Language models**: perplexity bars and the token heatmap for one sentence.
- [ ] **NER**: annotation tool mid-selection; Try NER with the CRF highlight; metrics with the silver-label warning.
- [ ] **Intent**: probability chart for a code-mixed query; confusion matrix.
- [ ] **Retrieval**: three method columns for the demo query; Recall/MRR table.
- [ ] **Evaluation report**: headline tiles, findings, coverage scorecard, limitations/ethics cards; the exported PDF.
- [ ] **Mobile (390 px)** chat page and **dark mode** evaluation page.
- [ ] **Swagger** `/docs` and a terminal with `pytest` passing and `demo_check.py` printing READY.
- [ ] **Docker**: `docker compose ps` with both services healthy.

## 10. Modules

| # | Page | Backend | Real implementation |
| --- | --- | --- | --- |
| 3-4 | `/corpus` | `/corpus/stats`, `/corpus/analyze` | ingestion, encoding repair, cleaning, stats; upload analysis, comparison, PNG export |
| 5 | `/embeddings` | `/embeddings/*` | gensim Word2Vec + FastText (subword OOV), PCA/t-SNE map |
| 6 | `/language-models` | `/lm/*` | from-scratch Kneser-Ney 1-4-grams + PyTorch LSTM on one split/vocabulary |
| 7 | `/ner` | `/ner/*` | annotation tool (spans → BIO/CoNLL), CRF and MuRIL, per-label P/R/F1 + confusion |
| 8 | `/intent` | `/intent/*` | TF-IDF (word + char) + LR and fine-tuned MuRIL, 5 classes |
| 9 | `/retrieval` | `/retrieval/*` | TF-IDF, e5-small + FAISS, cross-encoder rerank; Recall@k/MRR/latency |
| 10 | `/chat` | `/chat` | orchestration, confidence gating, KVK fallback, voice in/out (Web Speech API) |
| 11 | `/services` | `/mandi/*`, `/schemes/search`, `/summarize` | data.gov.in → cache → sample prices; scheme search; TextRank |
| 12 | `/evaluation` | `/evaluation/summary` | report built from every module's artifacts; Markdown/PDF export |
| 13 | n/a | all | API consistency, validation, error handling, tests, Docker, demo tooling |

Module-level notes:

- **Corpus**: the `/corpus` dashboard uploads `.txt`/`.md` (2 MB max) to `/corpus/analyze`, which always runs the real
  pipeline, and compares against another `stats.json` in the browser.
- **Embeddings / LM**: the tracked corpus has 689 tokens, so models trained on it alone get a small-corpus warning
  (`corpus.warning`, shown in the UI). Train them on the larger corpus (`make train-lm-big`) to clear it; retrieval,
  NER and the `/corpus` dashboard still use the tracked `docs.jsonl`, so the chat demo does not change.
- **NER**: silver labels come from the gazetteer, which the CRF also uses as a feature, so silver scores are inflated.
  No LOCATION examples exist yet (the CRF tags पंजाब as CROP).
- **Intent / retrieval**: seed data is hand-written by the team; treat scores as pipeline checks. TF-IDF has
  Recall@1 = 0 on Hinglish questions; the dense retriever helps (0.25).
- **Chat**: answers are extracted sentences (TextRank), not generated text. Below confidence 0.5 the bot says
  "मुझे पक्का नहीं पता, कृपया अपने नजदीकी KVK से संपर्क करें". The pesticide safety note is always appended. Voice input
  uses the browser's Web Speech API (Chrome sends audio to Google; Firefox has no support).
- **Mandi / schemes**: every mandi response states `data_mode` (`live | cache | sample | mock`). Scheme facts were
  written from public descriptions; verify against the official portals.
- **Evaluation**: missing artifacts produce a 200 partial report with rebuild commands.

## 11. Troubleshooting

| Symptom | Fix |
| --- | --- |
| Chat always answers "कृपया अपने नजदीकी KVK से संपर्क करें" | intent/retrieval artifacts missing in real mode: run section 4 (lite), then `demo_check.py` |
| `503 *_NOT_TRAINED` / `*_NOT_BUILT` | run the command in the error message; nothing needs restarting |
| `503 *_DEPENDENCY_MISSING` | install `backend/requirements-lite.txt` or `-ml.txt`, or build with `ML=full` |
| First chat answer takes 20-30 s | transformer models load lazily: set `WARM_MODELS=true` (default in compose) |
| Retrieval download fails with `HF_HUB_OFFLINE=1` set | unset it for the first run, then re-enable |
| `RETRIEVAL_INVALID` | the KB changed after the index was built: rerun `python -m scripts.retrieval` |
| Port 8000 busy | `uvicorn app.main:app --port 8001` and start Vite with `VITE_API_BASE=http://127.0.0.1:8001/api/v1` |
| Docker build times out on pip | network issue; the Dockerfile already retries; rerun `docker compose build` |
| Garbled Hindi in a Windows terminal | `$env:PYTHONIOENCODING = "utf-8"` or `chcp 65001` |

## 12. Project layout

```
backend/app/            FastAPI app: config, deps (mock/real dispatch + error mapping), errors, main
backend/app/schemas/    request/response contracts (one file per module; common.py has the text validators)
backend/app/routers/    one router per module
backend/app/nlp/        real implementations; hindi_text.py is the shared normalizer/tokenizer/segmenter
backend/mock/           mock responders that build the same schemas
backend/tests/          pytest suite
backend/Dockerfile      API image (ML=none|lite|full)
frontend/               Vite + React dashboard; src/api/{client,types}.ts mirror the schemas
frontend/Dockerfile     nginx image; frontend/nginx.conf proxies /api to the backend
scripts/<module>/       training/build CLIs (python -m scripts.<module>)
scripts/demo_check.py   pre-demo API check
data/                   tracked seeds/samples + generated corpus artifacts (git-ignored parts)
models/                 trained artifacts (git-ignored)
docs/API.md             API contract; docs/DEMO_SCRIPT.md judges' walkthrough
PROJECT_STATE.md        design decisions, verification log, open TODOs
```
