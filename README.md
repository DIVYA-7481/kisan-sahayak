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

## Language models

Module 6 trains unigram-to-4-gram models (interpolated Kneser-Ney, written from scratch in
`backend/app/nlp/ngram.py`; `--smoothing addk` switches to add-k) and a small PyTorch LSTM on the same
80/10/10 sentence split and shared vocabulary, so all five perplexities are comparable:

```bash
python -m scripts.lm                      # or: make lm
python -m scripts.lm --no-neural          # n-grams only (no PyTorch needed)
```

Artifacts go to `models/lm/`. Set `USE_MOCK_LM=false` to serve `/lm/perplexity`, `/lm/generate` and
`/lm/score`. The `/language-models` page shows the train/val/test perplexity chart, LSTM loss curves, a
next-word predictor with top-5 probability bars and a sentence scorer that colours each token by its
log-probability.

## NER studio

Module 7 has three parts on the `/ner` page:

1. **Annotate**: drag over tokens of a corpus sentence and press 1-8 to label it (CROP, DISEASE, SYMPTOM,
   PART, PESTICIDE, FERTILIZER, LOCATION, DOSAGE). Drafts are kept in the browser; "Save" writes
   `data/annotated/ner_annotations.jsonl` plus `ner_bio.jsonl` and `ner.conll`. JSON export/import is
   available for backups.
2. **Train** both models on the saved annotations:

   ```bash
   python -m scripts.ner train                       # CRF + MuRIL (or: make ner)
   python -m scripts.ner train --no-transformer      # CRF only
   python -m scripts.ner silver                      # gazetteer pre-labels for a pipeline smoke test
   python -m scripts.ner train --annotations data/annotated/silver/ner_annotations.jsonl
   ```

   The transformer downloads `google/muril-base-cased` (~950 MB) on first use; `--transformer-model
   ai4bharat/indic-bert` is an alternative.
3. **Try NER / Metrics**: set `USE_MOCK_NER=false` to highlight entities from either model, compare them
   side by side, and view per-label P/R/F1 plus the confusion matrix.

The seed gazetteer is `data/gazetteer/agri_gazetteer.tsv` (tab-separated `term<TAB>LABEL`).
Silver labels are only for testing the pipeline: the CRF also uses the gazetteer as a feature, so its
silver scores are inflated.

## Intent classifier

Module 8 classifies a query as `disease | price | scheme | weather | general`. The seed dataset is
`data/intents/intent_seed.tsv` (200 queries: Devanagari, Hinglish and code-mixed; `intent<TAB>style<TAB>query`).

```bash
python -m scripts.intent                       # TF-IDF + LR baseline and MuRIL (or: make intent)
python -m scripts.intent --no-transformer      # baseline only
```

Set `USE_MOCK_INTENT=false` to serve `/intent/predict` (probabilities for all five classes) and
`/intent/metrics`. The `/intent` page has the query box, a probability chart, a model table (accuracy,
macro-F1, per-script accuracy), the confusion matrix and the list of misclassified test queries. The seed
queries are hand-written, so treat the scores as a pipeline check, not as production accuracy.

## Retrieval QA

Module 9 answers a query from a knowledge base of advisory lines, KCC-style rows and a 105-entry hand-written
Q&A seed (`data/retrieval/kcc_seed.jsonl`), with three retrievers behind one interface: TF-IDF (word + char
n-grams), multilingual-e5-small with a FAISS index, and a cross-encoder that reranks the embedding top-10.

```bash
python -m scripts.retrieval                    # build the KB + index and evaluate (or: make retrieval)
python -m scripts.retrieval --lexical-only     # TF-IDF only, no model downloads
```

Set `USE_MOCK_RETRIEVAL=false` to serve `/retrieval/search?method=tfidf|embedding|transformer` and
`/retrieval/metrics`. The `/retrieval` page shows the three methods side by side with matched words
highlighted, then a metrics table (Recall@1/3/5, MRR, latency), a bar chart and failure cases from the
52-question evaluation set in `data/retrieval/eval_questions.jsonl`. The seed and the questions were written
by the project team, so the scores are a pipeline check, not production accuracy.

## Chatbot, mandi prices, schemes, summarizer

Modules 10 and 11 need the Module 7-9 models (`python -m scripts.ner`, `scripts.intent`, `scripts.retrieval`).
Set `USE_MOCK=false` (or `USE_MOCK_CHAT/MANDI/SCHEMES/SUMMARIZE=false`) to use the real implementations.

- `/chat` normalizes the message, classifies intent, tags entities, then routes: disease / weather / general to
  retrieval, price to the mandi module, scheme to scheme search. The reply is a 3-4 line Hindi extract of the top
  advisory. Below a confidence of 0.5 it answers "मुझे पक्का नहीं पता, कृपया अपने नजदीकी KVK से संपर्क करें". The
  pesticide-dosage safety note is always appended. The first request is slow because the models load lazily.
- The chat page has voice input (browser Web Speech API, hi-IN; Chrome sends the audio to Google, Firefox has no
  support) and read-aloud via `speechSynthesis`. `frontend/src/hooks/useSpeech.js` explains how to swap in Whisper
  or AI4Bharat later.
- `/services` has three tabs. **Mandi** reads data.gov.in (Agmarknet) when `DATA_GOV_API_KEY` is set in `.env`, else
  `data/mandi/cache.csv` (grown by earlier live fetches), else `data/mandi/sample_prices.csv`, whose numbers are
  illustrative. Every response carries `data_mode` so sample data is never shown as real. **Schemes** searches
  `data/schemes/schemes.jsonl` (PM-KISAN, PMFBY, KCC, PM-KUSUM, Soil Health Card, PMKSY, SMAM, PKVY, PM-KMY).
  **Summarizer** is extractive TextRank (word TF-IDF graph, or sentence-encoder graph with `method=embedding`).
- The scheme text is a summary written from public descriptions. Verify amounts, helplines and links against the
  official portals before relying on them.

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
- `scripts/lm`    n-gram + LSTM language-model training
- `scripts/ner`   silver labelling and CRF/transformer NER training
- `scripts/intent` TF-IDF + transformer intent training
- `scripts/retrieval` knowledge-base build, FAISS index and retrieval evaluation
- `data/intents` tracked intent seed dataset
- `data/retrieval` tracked KCC-style seed Q&A and the retrieval evaluation questions
- `data/gazetteer` tracked Hindi crop/disease/pesticide gazetteer
- `data/samples`  tracked tiny Hindi corpus; `data/raw`, `data/cleaned` are git-ignored
- `models/`       trained artifacts (git-ignored)
