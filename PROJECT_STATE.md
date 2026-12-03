# PROJECT_STATE.md — Kisan Sahayak

_Last updated: after Module 5 (FastText/Word2Vec training, embedding endpoints and the Embeddings Explorer)._

## Overview
Hindi agricultural advisory NLP system (crop disease, schemes, mandi prices) with a React dashboard and
FastAPI backend. University NLP project: Phase 1 = corpus analysis, Phase 2 = models.

## Stack
- Backend: Python 3.10+, FastAPI, pydantic v2 + pydantic-settings, pytest/httpx.
  Embedding runtime: numpy, gensim and scikit-learn are installed in `backend/.venv`; the full
  ML extras (pandas, sklearn-crfsuite, torch, transformers, sentencepiece) are listed in
  `backend/requirements-ml.txt` and are not installed yet.
- Frontend: React 18 + Vite 5 + Tailwind 3 + React Router 6 + Recharts + lucide-react,
  Noto Sans Devanagari + Inter. Pages are JSX; the API layer is TypeScript.
- Data: /data/{raw,cleaned,annotated,samples}; models: /models. `data/samples` is tracked;
  `data/raw`, `data/cleaned`, `data/annotated` and `models` are git-ignored except `.gitkeep`.
- Corpus pipeline: Python standard library; PDF extraction additionally needs the `pdftotext`
  binary from Poppler.

## Pipeline
Corpus: ingest (PDF/HTML/TXT/KCC CSV) -> encoding repair -> clean (HTML/headers/English audit) ->
sentence/token analysis -> `data/cleaned/stats.json` -> `/corpus/stats`.
Dashboard upload: `.txt`/`.md` file -> `POST /corpus/analyze` -> same aggregation code -> refreshed charts.
Embeddings: `data/cleaned/docs.jsonl` -> normalized sentences -> FastText + Word2Vec (gensim) ->
`models/*.model` + `embeddings_meta.json` -> `/embeddings/{neighbors,analogy,project,compare}`.

Runtime: query -> normalize/tokenize -> intent (disease/price/scheme/weather/general) -> NER (CROP, DISEASE,
SYMPTOM, PLANT_PART, PESTICIDE, FERTILIZER, LOCATION) -> retriever (TF-IDF -> embeddings -> transformer
reranker) -> answer/summarizer -> Hindi reply + source (KVK/ICAR) + follow-ups + safety disclaimer.

## Architecture decisions
### Backend
- API prefix /api/v1. All endpoints are POST JSON except GET /health. Full contract in docs/API.md.
- Every response has "mock": bool.
- Mock/real switch: backend/app/deps.py `dispatch(module, mock_fn, req, real_fn=None)`.
  USE_MOCK is the global flag; USE_MOCK_<MODULE> overrides one module
  (CORPUS, EMBEDDINGS, LM, NER, INTENT, RETRIEVAL, CHAT, MANDI, SCHEMES, SUMMARIZE, EVALUATION).
  Mock off and no real_fn gives HTTP 501 {"detail":{"code":"NOT_IMPLEMENTED",...}}.
- To make a module real: write the NLP function in app/nlp/<module>.py and change the router call to
  `dispatch("ner", mock_ner.predict, req, real_fn=ner.predict)`. Schemas and the frontend do not change.
- Errors: app.errors.ResourceNotFound gives 404; ValueError gives 422 (pydantic ValidationError is a ValueError, so a
  mock that violates its own schema shows up as 422; the contract tests catch it).
- Mocks live in backend/mock/ (top-level package `mock`, imported as `import mock.<name>`; run uvicorn/pytest from backend/).
  Each mock builds the real response schema. Shared sample data is in mock/data.py.
- Mock source names carry the suffix "(नमूना)" and mock content is illustrative, not agronomic advice.
- Shared Hindi utilities: backend/app/nlp/hindi_text.py (normalize, tokenize, tokenize_with_spans, split_sentences,
  content_tokens, HINDI_STOPWORDS, ABBREVIATIONS). Every module must use it.
  Rules: remove ZW chars, NFC (precomposed nukta letters are decomposed), Devanagari digits to ASCII,
  " | " to "।", danda/?/! end sentences, "." ends a sentence only when followed by whitespace,
  abbreviations (मि.ली., कि.ग्रा., से.मी., मि.मी., क्वि., ग्रा., हे., रु., डॉ., ली.) and decimals/thousands (2.5, 6,000) stay one token,
  hyphenated words (PM-KISAN, ई-केवाईसी) stay one token, Latin tokens are kept.
- Corpus pipeline lives in `scripts/corpus/` and is run from the repo root with
  `python -m scripts.corpus build`. It ingests PDF (`pdftotext`), HTML, TXT and KCC-style CSV; detects
  BOM/UTF-8/UTF-16/Windows-1252 and writes UTF-8/LF; strips HTML nav/header/footer, repeated running
  headers and page numbers; applies NFC/zero-width/digit normalization; tags and counts English fragments
  before removing English-only boilerplate (short code-mixed terms stay); and computes statistics.
- `data/cleaned/stats.json` is the corpus artifact. It contains the corpus-level metrics plus a compact
  `documents` array (category, source, sentence token lists, code-mixed examples) so the API can filter by
  category/source without re-reading the corpus. `data/cleaned/docs.jsonl` is the cleaned text corpus and
  `data/cleaned/english_fragments.jsonl` is the English audit.
- Source/category metadata comes from the first directory under the input root, an optional
  `file.ext.meta.json`, or CSV columns; otherwise a weighted keyword classifier assigns one of the five
  intent labels. The README in `scripts/corpus/` lists Hindi sources and collection rules.
- Real `/corpus/stats` reads `stats.json` at request time (cached by mtime), applies the existing
  category/source/top_n/stopword/ngram filters and returns the extended `CorpusStatsResponse` with
  `mock=false`. Missing/invalid artifacts return 503 (`CORPUS_NOT_BUILT`, `CORPUS_STATS_INVALID`,
  `CORPUS_STATS_INCOMPLETE`); mock mode is unaffected.
- `CorpusStatsResponse` now carries the whole analysis payload: full ranked `word_frequency`,
  `coverage_curve` (10/25/50/90/95%), sentence/word length bins plus mean/median/p90/min/max,
  `token_script_share` (token-level Devanagari/Latin/numeric), English and numeric token shares,
  `top_units`, `top_chemicals`, `generated_at` and `schema_version`. The same aggregation code in
  `app/nlp/corpus.py` serves both endpoints, so the contracts cannot drift.
- `POST /corpus/analyze` accepts `{filename, text, top_n, ngram, remove_stopwords}` as JSON (no
  `python-multipart` dependency) and always runs the real pipeline, even when `USE_MOCK_CORPUS=true`.
  It accepts `.txt`/`.md`, rejects other extensions with 422 `CORPUS_FILE_TYPE`, blank/wordless text with
  422 `CORPUS_TEXT_EMPTY` and files over 2 MB with 413 `CORPUS_TEXT_TOO_LARGE`. Uploaded documents are
  labelled source `Uploaded`, category `general`.
- Embedding training lives in `scripts/embeddings/` and is run from the repo root with
  `python -m scripts.embeddings`. Both gensim models share one normalized, casefolded sentence stream
  from `data/cleaned/docs.jsonl`; CLI flags configure `dim`, `window`, `min_count`, `epochs` and CBOW/skip-gram.
  Artifacts are `models/word2vec.model`, `models/fasttext.model` and `models/embeddings_meta.json`.
  The metadata records corpus counts, parameters, per-model vocabulary sizes and the top 500 words.
- Real embedding loading (`app/nlp/embeddings.py`) is lazy and cached by model-file mtime, so retraining
  is picked up without restarting the API. Missing files return 503 `EMBEDDINGS_NOT_BUILT`; missing
  gensim/numpy/scikit-learn returns 503 `EMBEDDINGS_DEPENDENCY_MISSING`; unreadable models return
  503 `EMBEDDINGS_INVALID`.
- Word2Vec returns no neighbours for OOV words (`in_vocab=false`). FastText computes a vector from
  character n-grams (`subword_fallback=true`) and can answer OOV queries. Every response includes the
  training `corpus` block (`num_docs`, `num_sentences`, `num_tokens`, `vocab_size`, `small_corpus`, `warning`).
- Projection uses scikit-learn PCA or t-SNE on L2-normalized vectors. PCA needs 3 usable words and t-SNE
  needs 5; below that the endpoint returns 422 `EMBEDDINGS_PROJECTION_TOO_SMALL` with `available`.
  `words` is an optional explicit list (max 200); otherwise the `top_n` most frequent training words are used.
- Neighbour categories (`crop | disease | pesticide | other`) come from `app/nlp/lexicons.py`, which now
  also holds crop/disease/pesticide term sets shared by the scatter plot.
- Unit and chemical lexicons live in `backend/app/nlp/lexicons.py` and are shared by the pipeline
  (`scripts/corpus/stats.py`) and the runtime aggregation (`app/nlp/corpus.py`).
- The frontend parses an uploaded comparison `stats.json` client-side; there is no comparison endpoint.
  Only numeric `num_tokens` and `vocab_size` are required, and missing metrics default to 0.
- NER offsets (start/end) are code-point offsets into the NORMALIZED text returned in the response.
- DISEASE label currently also covers pests (माहू, इल्ली); see open TODOs.
- `/evaluation/summary` is a new Module 2 contract. Its metrics are explicit sample values, not measurements
  of a trained model.

### Frontend
- `frontend/src/api/client.ts` exposes typed fetch helpers for every endpoint; `types.ts` mirrors the backend
  schemas. `VITE_API_BASE` overrides `/api/v1`; Vite proxies `/api` to `http://127.0.0.1:8000`.
- Preferences live in `context/PreferencesContext.jsx` and persist under `kisan.theme`, `kisan.lang` and
  `kisan.sidebar.collapsed`. A no-flash inline script in `index.html` applies the saved theme before React mounts.
- Bilingual copy is colocated with each page as `COPY.hi` / `COPY.en`; shared chrome strings are in `i18n.js`.
  The top bar switches the whole UI without a reload.
- Theme tokens are CSS variables in `index.css`; the forest/harvest/earth palette is in `tailwind.config.js`.
  `lib/chartTheme.js` supplies Recharts colours for the active theme.
- Reusable UI: `Card`, `StatTile`, `DataTable`, `ChartCard`, `Loader`/`Skeleton`/`PageLoader`, `ErrorBanner`,
  `SourceBadge`, `Badge`, `Button`, `EmptyState`, `ChartTooltip` and form controls. `useRequest` standardises
  loading/error/empty states and aborts stale requests.
- All nine pages are API-backed and clearly label sample data. Recharts animations are disabled so full-page
  screenshots and resizes never catch charts mid-animation.
- Module 4's `/corpus` dashboard adds a log-log Zipf chart, a coverage chart marking 10/25/50/90/95%,
  sentence/word length histograms, a token-script donut, a searchable full-vocabulary table, unit/chemical
  lists and an auto-generated Observations panel. Findings cover vocabulary richness, coverage concentration,
  unit-heavy text, dosage numbers inflating vocabulary, code-mixing, sentence length and the uploaded
  comparison corpus.
- The page has two upload widgets: a `.txt`/`.md` file analysed through `POST /corpus/analyze` (the response
  replaces every chart until "back to corpus"), and a comparison `stats.json` rendered as a delta table.
- Module 5's `/embeddings` explorer calls `/embeddings/compare` on search and `/embeddings/project` for the
  map. It shows FastText and Word2Vec neighbour tables side by side (rank, category, score), a PCA/t-SNE
  scatter coloured by crop/disease/pesticide/other with hover labels and click-to-inspect, a model/method/top-N
  control row, and the preset "Check: टमाटर should be near other crops". The preset reports crop neighbours
  when found and otherwise explains the small-corpus limitation instead of failing silently.
- The explorer displays `corpus.warning` as an amber banner with document/sentence/token/vocabulary counts.
  Mock mode uses a hand-written sample vocabulary and says so; real mode shows the trained-corpus warning.
- "Export charts as PNG" collects `[data-chart-export]` wrappers, rasterises each chart SVG onto a 1400 px
  white report canvas with title/date and downloads one PNG. It needs no extra npm dependency. New charts
  must add `data-chart-export` and `data-chart-title` to be included.
- `npm run typecheck` runs `tsc --noEmit`; `npm run build` produces the production bundle.

## Status
- [x] Kickoff: requirements acknowledged, structure proposed
- [x] Module 1: scaffold and contracts
- [x] Module 2: dashboard shell + all nine page UIs against the mock API
  - [x] Collapsible sidebar, mobile drawer, top bar, Hindi/English toggle, light/dark theme
  - [x] Reusable component library and typed API layer
  - [x] Loading, error, empty and retry states on every page
  - [x] `/evaluation/summary` backend contract and evaluation page
  - [x] Verified: backend 32 tests, `tsc --noEmit`, `npm run build`, all nine routes, mobile and dark layouts,
        language/theme/sidebar persistence, API status 11/11 mock modules
- [x] Module 3: Hindi corpus collection/cleaning pipeline + real corpus stats (Phase 1)
  - [x] `scripts/corpus/` ingest (PDF/HTML/TXT/KCC CSV), encoding repair, cleaning, segmentation/tokenization
  - [x] `data/cleaned/stats.json` with TTR, word frequency, coverage curve, length distributions,
        English/numeric shares, top units/chemicals, cleaning audit
  - [x] Tiny tracked sample corpus in `data/samples/` covering all five categories and three input formats
  - [x] `/corpus/stats` real implementation with category/source filters and 503 handling
  - [x] Verified: backend 50 tests, sample pipeline, real endpoint filters, frontend typecheck/build
- [x] Module 4: full Corpus Analysis dashboard (Phase 1)
  - [x] Stat tiles for tokens, types/vocabulary, TTR, sentences and average sentence length
  - [x] Log-log Zipf chart, coverage chart with 10/25/50/90/95% points, sentence/word histograms,
        token-script donut, searchable vocabulary table and unit/chemical lists
  - [x] Auto-generated Observations: vocabulary richness, coverage, unit-heavy text, dosage numbers,
        code-mixing, sentence length and comparison against an uploaded `stats.json`
  - [x] `.txt`/`.md` upload analysed through the real pipeline (`POST /corpus/analyze`)
  - [x] "Export charts as PNG" report image (1400 px, white background, no new dependencies)
  - [x] Verified: backend 52 tests, real and mock stats, upload/comparison/PNG in the browser,
        `tsc --noEmit`, `npm run build`
- [x] Module 5: Embeddings Explorer with trained vectors
  - [x] `scripts/embeddings/` trains FastText and Word2Vec on `data/cleaned/docs.jsonl` with configurable
        `dim`/`window`/`min_count`/`epochs`; saves `models/*.model` + `embeddings_meta.json`
  - [x] Real `/embeddings/neighbors`, `/analogy`, `/project` (PCA/t-SNE) and `/compare`
  - [x] FastText subword fallback for OOV; Word2Vec returns `in_vocab=false` with no neighbours
  - [x] Crop/disease/pesticide/other categories on neighbours and scatter points
  - [x] Dual neighbour tables, interactive 2D scatter, preset टमाटर check and small-corpus warning
  - [x] Verified: backend 66 tests, real/mock endpoints, `tsc --noEmit`, `npm run build`, browser smoke test
- [ ] Module 6: Language Models with real perplexity
- [ ] Module 7: NER Studio with a real CRF/MuRIL model
- [ ] Module 8: Intent Classifier with a trained model
- [ ] Module 9: Retrieval Comparison with a real index
- [ ] Module 10: Chatbot with the real pipeline
- [ ] Module 11: Mandi / Schemes / Summarizer with real services
- [ ] Module 12: Evaluation Report with real metrics

_Module numbering changed after Module 3: Module 4 is now the full Corpus Analysis dashboard.
Module 5 is the trained Embeddings Explorer; the remaining page-specific real implementations
follow as Modules 6–12._

## Verification (Module 5)
- Trained both models with `python -m scripts.embeddings --dim 100 --window 5 --min-count 1 --epochs 30`:
  **10 docs, 61 sentences, 689 tokens, 307 vocabulary items**; `embeddings_meta.json` records
  `small_corpus=true` and the 5,000-token recommendation warning.
- Real `/api/v1/embeddings/neighbors` with `USE_MOCK_EMBEDDINGS=false`: 200, `mock=false`,
  FastText and Word2Vec neighbours with category tags; FastText answers OOV words via
  `subword_fallback=true`; Word2Vec returns `in_vocab=false` with an empty list.
- Real `/embeddings/analogy`: 200 with ranked results. Real `/embeddings/project`: PCA returned
  200 points with explained variance 8.3% / 5.8%; t-SNE returned 307 points at `top_n=500`.
  A one-word PCA request returned 422 `EMBEDDINGS_PROJECTION_TOO_SMALL` with `available=1`.
- Real `/embeddings/compare` for `टमाटर`: 200 with both models, overlap and categories. The corpus is
  too small for meaningful crop clustering, so the preset check correctly reports
  "Preset check incomplete" and points to the small-corpus warning instead of pretending to pass.
- `cd backend; .\.venv\Scripts\python.exe -m pytest -q` -> **66 passed**.
- `cd frontend; npm run typecheck` -> clean; `npm run build` -> succeeds (bundle ~792.4 kB,
  Vite chunk-size warning only).
- Browser smoke test against the real backend: no console errors; dual neighbour tables, warning
  banner, preset result, PCA/t-SNE switching and 307-point scatter render; clicking a scatter point
  changes the queried word (धान) and refreshes both tables. Full-page screenshot reviewed.

## Verification (Module 4)
- Real `stats.json` rebuilt from `data/samples`: **10 docs, 61 sentences, 689 tokens, 307 types,
  TTR 0.4456**; coverage 10% = 3 types, 25% = 9, 50% = 41, 90% = 239, 95% = 273.
- Real `/api/v1/corpus/stats` with `USE_MOCK_CORPUS=false`: 200, `mock=false`, full vocabulary,
  coverage points, length summaries, token script share and unit/chemical lists.
- `POST /api/v1/corpus/analyze`: 200 in mock mode with `mock=false`; blank text -> 422
  `CORPUS_TEXT_EMPTY`; `.csv` -> 422 `CORPUS_FILE_TYPE`; >2 MB -> 413 `CORPUS_TEXT_TOO_LARGE`.
- `cd backend; .\.venv\Scripts\python.exe -m pytest -q` -> **52 passed**.
- `cd frontend; npm run typecheck` -> clean; `npm run build` -> succeeds (bundle ~783.8 kB,
  Vite chunk-size warning only).
- Browser smoke test against the real backend: no console errors; category filter (`disease` -> 281 tokens);
  vocabulary search (`गेहूं` -> rank 11, count 11); 37-token text upload refreshes every chart;
  comparison upload renders the delta table; Hindi/English toggle works.
- PNG export verified visually: `kisan-corpus-charts-2026-12-03.png`, ~452 kB, with all seven chart
  sections, donut labels and the report title.

## Verification (Module 3)
- `python -m scripts.corpus build` on `data/samples` -> **10 docs, 61 sentences, 689 tokens, 307 types,
  TTR 0.4456**; categories `disease/price/scheme/weather/general` all present; sources include
  KVK, ICAR, Agmarknet, कृषि मंत्रालय/PIB and Wikipedia.
- Coverage curve: 10% = 3 types, 25% = 9, 50% = 41, 90% = 239, 95% = 273.
- Real `/api/v1/corpus/stats` with `USE_MOCK_CORPUS=false`: 200, `mock=false`; `category=price` -> 3 docs;
  missing `stats.json` -> 503 `CORPUS_NOT_BUILT`.
- `cd backend; .\.venv\Scripts\python.exe -m pytest -q` -> **50 passed**.
- `cd frontend; npm run typecheck` and `npm run build` -> clean/succeeds.

## Verification (Module 2)
- `cd backend; .\.venv\Scripts\python.exe -m pytest -q` -> **32 passed**.
- `cd frontend; npm run typecheck` -> clean.
- `cd frontend; npm run build` -> succeeds (bundle ~735.8 kB; Vite chunk-size warning only).
- Browser smoke test: all nine routes render their headings and mock content with no console errors.
- Responsive checks: desktop 1440 px, mobile 390 px; dark + English variants captured.
- Preferences verified: language (`hi`/`en`), theme (`light`/`dark`) and collapsed sidebar survive reload.

## File list
Root: .env.example, .gitignore, Makefile, README.md, PROJECT_STATE.md, docs/API.md,
scripts/{run_backend.sh, run_frontend.sh, run_backend.ps1, run_frontend.ps1},
scripts/corpus/{__init__.py, __main__.py, cli.py, encoding.py, metadata.py, cleaning.py, ingest.py,
  stats.py, paths.py, README.md},
scripts/embeddings/{__init__.py, __main__.py, train.py, README.md},
data/{raw,cleaned,annotated}/.gitkeep, data/samples/{README.md, kvk/*, icar/*, agmarknet/*, pib/*,
  wikipedia/*}, models/{.gitkeep, word2vec.model, fasttext.model, embeddings_meta.json}

backend/: requirements.txt, requirements-ml.txt, pytest.ini
backend/app/: __init__.py, config.py, errors.py, deps.py, main.py
backend/app/nlp/: __init__.py, hindi_text.py, corpus.py, lexicons.py, embeddings.py
backend/app/schemas/: __init__.py, common.py, corpus.py, embeddings.py, lm.py, ner.py, intent.py, retrieval.py,
  chat.py, mandi.py, schemes.py, summarize.py, evaluation.py
backend/app/routers/: __init__.py, health.py, corpus.py, embeddings.py, lm.py, ner.py, intent.py, retrieval.py,
  chat.py, mandi.py, schemes.py, summarize.py, evaluation.py
backend/mock/: __init__.py, data.py, corpus.py, embeddings.py, lm.py, ner.py, intent.py, retrieval.py, chat.py,
  mandi.py, schemes.py, summarize.py, evaluation.py
backend/tests/: conftest.py, test_hindi_text.py, test_api_contracts.py, test_corpus_pipeline.py, test_embeddings.py

frontend/: package.json, vite.config.js (proxy /api to :8000), tailwind.config.js, postcss.config.js,
  tsconfig.json, index.html, public/favicon.svg
frontend/src/: main.jsx, App.jsx, index.css, i18n.js, vite-env.d.ts
frontend/src/api/: client.ts (typed fetch helpers, ApiError, VITE_API_BASE), types.ts (request/response contracts)
frontend/src/config/pages.js (9 pages: key, path, label, hi, phase, blurb)
frontend/src/context/PreferencesContext.jsx (theme/language/sidebar persistence)
frontend/src/hooks/useRequest.js
frontend/src/lib/: chartTheme.js, cn.js, format.js
frontend/src/components/: Layout, Sidebar, TopBar, ApiStatus, PageHeader, Card, StatTile, DataTable, ChartCard,
  ChartTooltip, Loader, ErrorBanner, SourceBadge, Badge, Button, EmptyState, controls (.jsx)
frontend/src/pages/: CorpusAnalysis, EmbeddingsExplorer, LanguageModels, NerStudio, IntentClassifier,
  RetrievalComparison, Chatbot, ServicesHub, EvaluationReport (.jsx; API-backed views)

Routes: / redirects to /corpus; /corpus, /embeddings, /language-models, /ner, /intent, /retrieval, /chat, /services, /evaluation.

## API endpoints (all under /api/v1; see docs/API.md for JSON)
- GET  /health
- POST /corpus/stats          {category?, source?, top_n, remove_stopwords, ngram}
- POST /corpus/analyze        {filename, text, top_n, remove_stopwords, ngram}  (always real)
- POST /embeddings/neighbors  {word, model: word2vec|fasttext, top_k}
- POST /embeddings/analogy    {positive[], negative[], model: word2vec|fasttext, top_k}
- POST /embeddings/project    {model, method: pca|tsne, words?[], top_n}
- POST /embeddings/compare    {word, top_k}
- POST /lm/perplexity         {text, models[]: unigram|bigram|trigram|muril|indicbert}
- POST /ner/predict           {text, model: crf|muril}
- POST /intent/predict        {text, model: tfidf_lr|muril}
- POST /retrieval/search      {query, method: tfidf|embedding|transformer, top_k, category?}
- POST /chat                  {message, session_id?, history[]}
- POST /mandi/price           {crop, market?, state?, days}
- POST /schemes/search        {query, category?, top_k}
- POST /summarize             {text, max_sentences, method: extractive|abstractive}
- POST /evaluation/summary    {include_examples}

## Data formats
Produced by Module 3:
- Raw corpus JSONL (`data/raw/ingested.jsonl`): {"id","text","source","category","title","url","date",
  "kind","path","meta"}.
- Cleaned corpus JSONL (`data/cleaned/docs.jsonl`): the same fields plus normalized `text` and
  `cleaning` counters (English fragments/tokens/removed segments, removed lines, had_html).
- Corpus statistics (`data/cleaned/stats.json`): corpus-level metrics, `word_frequency`, `coverage_curve`
  (target/types/tokens/share for 10/25/50/90/95%), sentence/word/doc length distributions plus
  `sentence_length_summary`/`word_length_summary` (mean, median, p90, min, max), `script_share`,
  `token_script_share`, English/numeric shares, `top_units`, `top_chemicals`, `category_counts`,
  `source_counts`, `cleaning`, `metadata`, and a compact `documents` array (id, source, category,
  sentence token lists, code-mixed examples) for API filtering.
- English audit (`data/cleaned/english_fragments.jsonl`): {"doc_id","fragment","words","removed"}.
- Categories: disease|price|scheme|weather|general; sources are open labels such as KVK, ICAR,
  कृषि मंत्रालय/PIB, Agmarknet, Wikipedia, KCC, Agri News.

Produced by Module 5 (embedding training):
- Embedding models: `models/word2vec.model` and `models/fasttext.model` (gensim binaries).
  FastText also writes `fasttext.model.wv.vectors_ngrams.npy` (its subword matrix; large because
  gensim's default bucket count is 2,000,000); keep it next to the model when copying artifacts.
- Embedding metadata (`models/embeddings_meta.json`): `schema_version`, `trained_at`, `docs_path`,
  `params` (dim, window, min_count, epochs, sg, seed), `corpus` counts (`num_docs`, `num_sentences`,
  `num_tokens`, `vocab_size`, `small_corpus`, `warning`), a `models` object with each model's file,
  vocabulary size and dim, and the `top_words` list (most frequent 500). Every embedding API response
  returns the `corpus` block.

Still planned:
- NER BIO JSONL (data/annotated): {"id","tokens":[...],"tags":[...]} using labels CROP, DISEASE, SYMPTOM,
  PLANT_PART, PESTICIDE, FERTILIZER, LOCATION; tags built from hindi_text.tokenize.
- Intent JSONL: {"id","text","intent"}
- Retrieval pairs JSONL: {"query","doc_id","relevance"}
- Mock retrieval docs: D001-D010 in backend/mock/data.py (doc_id, category, title, source{name,url}, text).

## How to run
- `make dirs setup test dev` (or `scripts/run_backend.*` and `scripts/run_frontend.*`).
- Corpus pipeline: `python -m scripts.corpus build` (or `make corpus`); see `scripts/corpus/README.md`.
- Real corpus API: set `USE_MOCK_CORPUS=false` after generating `data/cleaned/stats.json`.
- Embedding training: `pip install -r backend/requirements-ml.txt` (or `make setup-ml`), then
  `python -m scripts.embeddings --dim 100 --window 5 --min-count 1 --epochs 30` (or `make embeddings`);
  see `scripts/embeddings/README.md`.
- Real embedding API: set `USE_MOCK_EMBEDDINGS=false` after the models exist in `models/`; retraining is
  picked up without a restart because models are cached by file mtime.
- The dashboard upload widget works in both mock and real mode because `/corpus/analyze` always runs
  the real pipeline; uploaded results are not persisted.
- Backend http://127.0.0.1:8000 (docs at /docs); frontend http://localhost:5173.
- Frontend checks: `npm run typecheck`, `npm run build`.

## Open TODOs / questions
- Collect and license the real Hindi corpus. The tracked `data/samples` corpus is illustrative; use the
  source list and metadata rules in `scripts/corpus/README.md`, then rerun `python -m scripts.corpus build`.
- `pdftotext` is not installed in this environment, so the PDF branch is covered by a clear-error path
  and needs a smoke test on a machine with Poppler.
- `stats.json` embeds per-document sentence tokens for filtering. If the real corpus grows to many
  thousands of documents, move those records to a separate JSONL file or a small database.
- Confirm the revised module numbering (Module 2 = shell, Modules 3–4 = corpus pipeline/dashboard,
  Module 5 = embeddings, Modules 6–12 = remaining real page implementations).
- Decide: add a PEST label, or keep DISEASE for diseases and pests?
- Tokenizer: URLs/emails (pmkisan.gov.in) are currently split into pieces; add a URL token rule.
- Normalization: chandrabindu vs anusvara (गेहूँ / गेहूं) is NOT unified; decide for the embeddings and retrieval modules.
  The mock keeps display variants distinct while lookup aliases them; real vectors need an explicit policy.
  Removing ZWJ/ZWNJ can change rare conjunct rendering; revisit if the corpus needs it.
- Module 5 is complete, but the tracked corpus is only 689 tokens, so FastText/Word2Vec neighbours are
  near-uniform and the टमाटर preset cannot find crop words. Add at least ~5,000 cleaned Hindi tokens and
  rerun `python -m scripts.corpus build` + `python -m scripts.embeddings` to make the explorer meaningful.
- `CorpusStatsResponse.word_frequency` contains the full vocabulary and can be large for a real corpus.
  Add pagination or a dedicated vocabulary endpoint if the payload becomes a problem.
- `/corpus/analyze` sends the file as a JSON string (no multipart dependency); the 2 MB text cap and the
  API's request-size limits should be revisited if larger uploads are needed.
- PNG export is client-side and rasterises the current chart SVGs; if a chart is off-screen or not yet
  rendered, it may be skipped. Charts must keep the `data-chart-export`/`data-chart-title` attributes.
- NER annotations, intent labels, retrieval pairs and service data still need to be produced (the corpus
  pipeline is now available for building them).
- Retrieval mock uses a 10-doc sample and simulated latencies; the real index comes with Module 9.
- Chat sessions are in memory only; persist or expire them when the real chatbot lands.
- Evaluation metrics are sample values; replace them with measured results after training.
- Bundle is ~792.4 kB (Recharts-heavy); consider route-level code splitting before production.
- Python 3.10 / Node 18+ assumed; confirm your environment (Windows vs Linux/macOS).
