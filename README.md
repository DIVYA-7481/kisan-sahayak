# Kisan Sahayak (किसान सहायक)

Hindi agricultural advisory NLP system: FastAPI backend + React dashboard.

## Quick start (Linux/macOS)

    make dirs setup
    make test
    make dev          # backend :8000, frontend :5173

Windows (PowerShell): run `scripts/run_backend.ps1` and `scripts/run_frontend.ps1` in two terminals.

- Dashboard: http://localhost:5173
- Swagger:   http://127.0.0.1:8000/docs
- API spec:  docs/API.md

## Corpus pipeline

Module 3 collects and cleans Hindi agricultural text. The tracked sample corpus in
`data/samples/` lets the pipeline run immediately:

```bash
python -m scripts.corpus build
```

This writes `data/raw/ingested.jsonl`, `data/cleaned/docs.jsonl`,
`data/cleaned/stats.json` and an English-fragment audit. Set
`USE_MOCK_CORPUS=false` to serve the generated statistics through
`POST /api/v1/corpus/stats`; without `stats.json` real mode returns 503 with
`CORPUS_NOT_BUILT`.

Supported inputs are PDF (`pdftotext`), HTML, TXT and KCC-style CSV. Source
collection links, metadata rules and the cleaning/statistics schema are in
[`scripts/corpus/README.md`](scripts/corpus/README.md).

## Corpus dashboard

The `/corpus` page (Module 4) shows corpus size, vocabulary/TTR, a log-log Zipf
chart, coverage at 10/25/50/90/95% of tokens, sentence and word length
distributions, a token-script donut and a searchable vocabulary table. An
Observations panel turns the numbers into plain-language findings, including
unit-heavy text, code-mixing and dosage numbers that inflate the vocabulary.

- **Analyse a new file**: upload a `.txt` or `.md` file (2 MB max). The page calls
  `POST /api/v1/corpus/analyze`, which always runs the real pipeline and refreshes
  every chart. Use "Back to corpus" to return to the generated snapshot.
- **Compare corpora**: upload another corpus `stats.json` (for example general
  news text) to get a side-by-side delta table and a comparison finding.
- **Export**: "Export charts as PNG" builds one white report image with the title,
  date and every chart, and downloads it as `kisan-corpus-charts-YYYY-MM-DD.png`.

The upload and export work in mock mode too; the comparison file is parsed in the
browser and never uploaded to the server.

## Embedding models

Module 5 trains FastText and Word2Vec on the cleaned corpus. Install the ML extras,
build the corpus, then train:

```bash
pip install -r backend/requirements-ml.txt
python -m scripts.corpus build
python -m scripts.embeddings --dim 100 --window 5 --min-count 1 --epochs 30
```

The script writes `models/word2vec.model`, `models/fasttext.model` and
`models/embeddings_meta.json`. Set `USE_MOCK_EMBEDDINGS=false` to serve them through
`/api/v1/embeddings/neighbors`, `/analogy`, `/project` and `/compare`. The `/embeddings`
page compares both models side by side, plots a PCA/t-SNE map coloured by crop, disease,
pesticide or other, and includes a preset check that टमाटर should sit near other crops.

The tracked sample corpus is tiny (10 docs, 61 sentences, 689 tokens), so the API returns
a `corpus.warning` and the UI shows it. Neighbours are illustrative until more Hindi text is
added and the models are retrained. See [`scripts/embeddings/README.md`](scripts/embeddings/README.md).

## Mock mode

`USE_MOCK=true` (default) serves realistic Hindi sample responses from `backend/mock/`.
Set `USE_MOCK_<MODULE>=false` to switch one module to its real implementation
(returns 501 until that module is built). Mock content is illustrative, not agronomic advice.

## Layout

- `backend/app`   FastAPI app, schemas (contracts), routers, shared Hindi text utils
- `backend/mock`  mock responders, one per endpoint
- `frontend`      Vite + React + Tailwind dashboard (9 pages)
- `scripts/corpus` Hindi ingestion, encoding repair, cleaning and statistics pipeline
- `scripts/embeddings` FastText/Word2Vec training and metadata writer
- `data/samples`  tracked tiny Hindi corpus; `data/raw`, `data/cleaned` are git-ignored
- `models/`       trained artifacts (git-ignored)
