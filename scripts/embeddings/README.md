# Embedding training

Trains FastText and Word2Vec on the cleaned Hindi corpus and writes the artifacts used by
the `/embeddings/*` API and the Embeddings Explorer page.

## Install

The training runtime needs gensim, numpy and scikit-learn (already listed in
`backend/requirements-ml.txt`):

```bash
pip install -r backend/requirements-ml.txt
```

## Build the corpus first

```bash
python -m scripts.corpus build
```

This writes `data/cleaned/docs.jsonl`. The embedding script reads that file, not
`data/cleaned/stats.json`.

## Train

```bash
python -m scripts.embeddings
python -m scripts.embeddings --dim 100 --window 5 --min-count 1 --epochs 30
python -m scripts.embeddings --docs data/cleaned/docs.jsonl --model-dir models
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `--docs` | `data/cleaned/docs.jsonl` | cleaned input JSONL |
| `--model-dir` | `models` | output directory |
| `--dim` | `100` | vector size, 10-500 |
| `--window` | `5` | context window |
| `--min-count` | `1` | minimum token frequency |
| `--epochs` | `30` | training epochs |
| `--cbow` | off | use CBOW instead of skip-gram |

Both models use the same normalized, casefolded sentence stream. FastText uses character
n-grams of length 3-5 so it can answer out-of-vocabulary words; Word2Vec returns no
neighbours for unknown words.

## Output

```text
models/
  word2vec.model
  fasttext.model
  fasttext.model.wv.vectors_ngrams.npy
  embeddings_meta.json
```

FastText saves its subword matrix as a separate `.wv.vectors_ngrams.npy` file; keep it beside
`fasttext.model` (it is large because gensim uses 2,000,000 buckets by default).

`embeddings_meta.json` records training parameters, corpus counts, per-model vocabulary
sizes and the most frequent 500 words. It also carries a `corpus.small_corpus` flag and a
`warning` when the corpus is under 5,000 tokens or 100 vocabulary items. The API returns
this object on every embedding response and the frontend shows the warning.

The sample corpus in `data/samples/` produces only 10 documents, 61 sentences, 689 tokens
and 307 vocabulary items. Neighbours are therefore illustrative, not a quality benchmark.
Add cleaned Hindi agricultural text and rerun both commands for meaningful vectors.

## Serve the real models

```bash
# PowerShell
$env:USE_MOCK_EMBEDDINGS = "false"
cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

The API loads models lazily and caches them by file modification time, so retraining while
the server is running is picked up on the next request. Missing model files return
`503 EMBEDDINGS_NOT_BUILT`; missing gensim/numpy/scikit-learn returns
`503 EMBEDDINGS_DEPENDENCY_MISSING`.

## Endpoints

- `POST /api/v1/embeddings/neighbors` — top-k cosine neighbours for one word.
- `POST /api/v1/embeddings/analogy` — `positive[0] + positive[1] - negative[0]`.
- `POST /api/v1/embeddings/project` — PCA or t-SNE 2D coordinates for a word list or the
  top-N training words.
- `POST /api/v1/embeddings/compare` — FastText vs Word2Vec for one word, with overlap.

Full JSON contracts are in [`docs/API.md`](../../docs/API.md).

## Test

```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

`backend/tests/test_embeddings.py` trains a tiny temporary model, then covers neighbours,
OOV behaviour, analogy, PCA/t-SNE projection, comparison, missing models and the
too-few-words error.
