# PROJECT_STATE.md — Kisan Sahayak

_Last updated: after Module 13 (integration and polish: one error envelope, input validation, optional bodies, global error handling, request-size guard, startup warm-up, 158 new tests for segmentation/tokenization/intent/retrieval/API conventions, Docker + compose, README, demo script and `scripts/demo_check.py`). Module 12 added the evaluation report, Module 11 mandi/schemes/summarizer, Module 10 the chatbot, Modules 6-9 the language models, NER, intent and retrieval._

## Overview
Hindi agricultural advisory NLP system (crop disease, schemes, mandi prices) with a React dashboard and
FastAPI backend. University NLP project: Phase 1 = corpus analysis, Phase 2 = models.

## Stack
- Backend: Python 3.10+, FastAPI, pydantic v2 + pydantic-settings, pytest/httpx.
  ML extras come in two tiers: `backend/requirements-lite.txt` (numpy, scikit-learn, gensim, sklearn-crfsuite:
  everything on the TF-IDF / CRF / n-gram / Word2Vec path, including the full chat) and
  `backend/requirements-ml.txt` (`-r requirements-lite.txt` + torch, transformers, sentencepiece, faiss-cpu).
  pandas was dropped in Module 13: nothing imports it. The core API still starts without the extras; real
  endpoints return 503 `*_DEPENDENCY_MISSING` instead.
- Deployment: `backend/Dockerfile` (`ML=none|lite|full` build arg), `frontend/Dockerfile` (Vite build served by
  nginx, which proxies `/api` to the backend), `docker-compose.yml` (ports 8080/8000, `./data` and `./models` bind
  mounts, `hf-cache` volume, real mode + warm-up by default).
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
Language models: `docs.jsonl` -> sentences -> 80/10/10 split -> shared vocabulary -> KN n-grams (1-4) + LSTM ->
`models/lm/` -> `/lm/{perplexity,generate,score}`.
NER: corpus sentences + gazetteer suggestions -> annotation tool -> `data/annotated/` (spans JSONL, BIO JSONL,
CoNLL) -> 80/20 split -> CRF + MuRIL -> `models/ner/` -> `/ner/{predict,compare,metrics}`.
Intent: `data/intents/intent_seed.tsv` -> stratified 80/20 split -> TF-IDF + LogisticRegression and fine-tuned
MuRIL -> `models/intent/` -> `/intent/{predict,metrics}`.
Retrieval: `docs.jsonl` (advisory lines + KCC rows) + `data/retrieval/kcc_seed.jsonl` -> `data/cleaned/kb.jsonl` ->
TF-IDF / multilingual-e5-small + FAISS / cross-encoder rerank -> `models/retrieval/` -> `/retrieval/{search,metrics}`;
`data/retrieval/eval_questions.jsonl` drives Recall@k, MRR and latency.

Runtime: query -> normalize/tokenize -> intent (disease/price/scheme/weather/general) -> NER (CROP, DISEASE,
SYMPTOM, PLANT_PART, PESTICIDE, FERTILIZER, LOCATION, DOSAGE) -> retriever (TF-IDF -> embeddings -> transformer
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
- Errors (revised in Module 13): `deps.run_mapped` maps `app.errors.ResourceNotFound(message, code)` to 404, a
  pydantic `ValidationError` raised inside a handler to 500 `INTERNAL_SCHEMA_ERROR` (it is a server bug; it used to
  surface as a misleading 422), and any other `ValueError` to 422 `INVALID_INPUT`. All bodies are
  `{"detail": {"code", "message", ...}}`; only request validation keeps FastAPI's list. See "Module 13" below.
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

#### Module 6: language models
- n-gram models are written from scratch in `app/nlp/ngram.py` (`NGramLM`) rather than with NLTK/kenlm:
  the counts are small, the KN recursion is short, and it makes every probability inspectable for the
  next-word and per-token views. Smoothing is interpolated Kneser-Ney with a fixed discount D=0.75
  (continuation counts for lower orders, uniform base, every distribution sums to 1); `--smoothing addk`
  switches orders 2-4 to add-k. The unigram is the order-1 KN/add-k model.
- One vocabulary for all five models: training words with count >= `min_count` (default 2) plus `<unk>` and
  `</s>`; numbers collapse to `<num>`, punctuation is dropped. The LSTM's input-only `<pad>`/`<s>` logits are
  masked to -inf so it predicts over exactly the same set. This is what makes n-gram and LSTM perplexities
  comparable (MuRIL pseudo-perplexity was dropped from the contract for this reason).
- Perplexity counts every word plus the final `</s>`. Split is sentence-level 80/10/10 with seed 42.
- LSTM (`app/nlp/neural_lm.py`): embedding 64, one LSTM layer of 128, dropout 0.3, Adam lr 3e-3, gradient
  clipping 1.0, early stopping on validation loss (patience 5), best checkpoint kept. The per-epoch
  train/val loss and val perplexity are stored in `lm_meta.json` for the loss-curve chart.
- Real LM loading (`app/nlp/lm.py`) is lazy and mtime-cached like embeddings. `/lm/perplexity` skips models
  that cannot be loaded and lists them in `notes`; `/lm/generate` and `/lm/score` fail with 503
  `LM_NOT_TRAINED | LM_INVALID | LM_DEPENDENCY_MISSING | LM_MODEL_UNAVAILABLE`.
- `/lm/generate` uses the last sentence of the seed as history, never offers `<unk>` and stops the greedy
  continuation at `</s>`. A retrain without the LSTM deletes a stale `lstm.pt`.

#### Module 7: NER
- Label set adds `DOSAGE`. The request's "PART" is kept as `PLANT_PART` in the contract (the UI shows "PART")
  so earlier mocks/types stay valid. `/ner/predict` model names are now `crf | transformer` (was `muril`);
  the transformer's actual checkpoint is reported in `model_name`.
- Gazetteer: `data/gazetteer/agri_gazetteer.tsv` (tracked, ~330 `term<TAB>LABEL` lines incl. multi-word terms
  and spelling variants), loaded by `app/nlp/gazetteer.py` with longest-match-first lookup. DOSAGE is a rule
  (number/range + unit, optional `प्रति` + unit) because doses are open-class.
- Annotation storage (`app/nlp/ner_data.py`): character spans in `ner_annotations.jsonl` are the source of
  truth; `ner_bio.jsonl` and `ner.conll` are regenerated on every save with an atomic `os.replace`. Spans
  must sit on `hindi_text.tokenize` boundaries and not overlap (422 `ANNOTATION_INVALID`). Sentence ids are
  `<doc_id>:<index>`; sentences with fewer than three word tokens are skipped.
- `/ner/sentences`, `/ner/annotations` and `/ner/annotations/save` always use the real corpus/files, even in
  mock mode, like `/corpus/analyze`.
- CRF features (`app/nlp/ner_features.py`): word, prefixes 1-3, suffixes 1-4 (Devanagari matras are separate
  code points, so short suffixes capture inflection such as -ों/-ियों), word shape, number/unit/stopword/
  chemical-suffix flags, gazetteer B/I tag, and +-2 context features. Trained with L-BFGS (c1=c2=0.1).
- Transformer (`app/nlp/ner_transformer.py`, `scripts/ner/train.py`): `AutoModelForTokenClassification`,
  default `google/muril-base-cased`. Subword alignment labels only the first subword of each word (others
  -100) using the fast tokenizer's `word_ids()`; prediction reads the first subword and repairs invalid BIO.
  Plain PyTorch loop: AdamW, linear warmup, clip 1.0, 20 epochs; encoder lr 5e-5, classification head
  lr 1e-3 (discriminative learning rates, `--head-lr`).
- MuRIL quirk: the final LayerNorm of `google/muril-base-cased` has mean |gamma| ~0.015, so the last hidden
  layer has token norms ~0.6 while layers 1-11 are ~8. A freshly initialised head on those features barely
  learns: the first run (single lr 5e-5, 8 epochs) went from loss 2.82 to 2.60 and tagged every token `O`.
  `_restore_output_scale` in `scripts/ner/train.py` multiplies that LayerNorm's gamma and beta by one factor
  (x66) when mean |gamma| < 0.1. Directions and relative feature weights are unchanged, and the rescaled
  weights are saved with the model. In an 18-step probe this took the loss from 2.40 to 0.45 at the same head
  lr. Models with a normal final LayerNorm (e.g. IndicBERT) are left untouched.
- Evaluation (`app/nlp/ner_eval.py`): exact-match entity P/R/F1 per label, micro and macro (seqeval-style,
  written from scratch) plus a token-level confusion matrix over `O` + the 8 entity types (B-/I- collapsed).
- If the transformer is skipped or fails, `transformer_error` is recorded and any old `models/ner/transformer/`
  is deleted so the served models always match `ner_metrics.json`. `/ner/compare` reports an untrained model
  as `available:false` instead of failing.

#### Module 8: intent classification
- Seed data: `data/intents/intent_seed.tsv` (tracked), `intent<TAB>style<TAB>query`, 200 queries, 40 per intent.
  Styles: `dev` Devanagari (110), `hin` Hinglish = Hindi in Latin script (45), `mix` Devanagari + English
  words (45). The loader (`app/nlp/intent_data.py`) rejects unknown labels/styles and duplicate queries
  (after casefold), and a test checks each row's style against its script. General covers greetings, bot
  questions and generic agronomy (sowing time, soil testing), so it is deliberately confusable with disease.
- Split: one stratified 80/20 split (160/40, 8 test queries per intent, seed 42) shared by both models.
- Baseline (`scripts/intent/train.py`): `FeatureUnion` of TF-IDF word 1-2-grams and `char_wb` 2-4-grams ->
  `LogisticRegression(C=10)`. Word tokens come from `hindi_text.tokenize`, not scikit-learn's default token
  pattern, which splits Devanagari words at vowel signs (matras are not `\w`). Character n-grams absorb
  romanised-spelling variation (gehu/gehun). Text is casefolded for Latin tokens.
  The alternative to hand-built features is fine-tuning only; I kept the baseline because it is the
  interpretable reference: `matched_keywords` are the word n-grams with the largest coefficient x TF-IDF weight.
- Transformer: `AutoModelForSequenceClassification` on `google/muril-base-cased` (the contract name stays
  `muril` for any encoder; `model_name` reports the real one). AdamW, 15 epochs, batch 16, encoder lr 5e-5, head
  lr 1e-3, linear warmup. The MuRIL LayerNorm rescale from Module 7 moved to
  `app/nlp/transformer_utils.py::restore_output_scale` and is used by both NER and intent training. Without it
  the loss sat at ln 5 = 1.61 for three epochs and was still 0.56 after 15 (test accuracy 0.900, 4 errors); with
  it the loss reaches ~0 by epoch 6 (test accuracy 0.925, 3 errors). The 1-query difference is within noise; the
  rescale was chosen from the training-loss curve, not the test score.
- Evaluation (`models/intent/intent_metrics.json`): accuracy, macro-F1, per-class P/R/F1/support, confusion
  matrix, accuracy per script style, misclassified test queries with the model's confidence, and 5-fold
  cross-validation over all 200 queries for the baseline. There is no validation split and no early stopping:
  the transformer uses the last epoch.
- Runtime (`app/nlp/intent.py`): models are loaded lazily and cached by mtime. `/intent/predict` returns all five
  class probabilities (they sum to 1). Errors: 503 `INTENT_NOT_TRAINED | INTENT_DEPENDENCY_MISSING |
  INTENT_INVALID`. A failed or skipped transformer run deletes any older `models/intent/transformer/`.
- Contract changes: `IntentResponse` gained optional `model_name`; new `POST /intent/metrics`. The 501 contract
  test used `/retrieval/search` after Module 8 and uses `/chat` since Module 9 (the next module without a real
  implementation).

#### Module 9: retrieval QA
- Knowledge base (`app/nlp/retrieval_kb.py`, built to `data/cleaned/kb.jsonl`, git-ignored). Entry =
  `{id, question, answer, crop, category, source, url, origin, doc_id}` with three origins:
  `advisory` (one line of a cleaned advisory; the advisory title acts as the question, id `<doc id>#<line>`, so
  ids are stable only while the cleaned document is unchanged), `kcc` (a CSV row; the corpus pipeline stores
  `query + answer` in `text` and the query in `title`, so the split is recovered from those) and `seed` (hand-written
  Q&A in `data/retrieval/kcc_seed.jsonl`, tracked). Reason for the seed: the cleaned sample corpus has 10
  documents and only 3 Q&A rows, which cannot support retrieval or evaluation. Seed answers avoid price figures
  and cite portal home pages (agmarknet, pmkisan, pmfby, IMD) only where one exists; otherwise `url` is null.
  Nothing in the seed is real Kisan Call Centre data; the field names follow that schema so real rows can replace it.
- One interface (`app/nlp/retrieval.py::Retriever.search(query, top_k, category) -> [(kb row, score)]`) with three
  implementations. (1) `TfidfRetriever`: word 1-2-grams + `char_wb` 2-4-grams (same features as the intent
  baseline); score = mean of the two cosines; refitted from the KB at load time (milliseconds), which cannot go
  stale, instead of pickling. (2) `EmbeddingRetriever`: `intfloat/multilingual-e5-small` (mean pooling, L2
  normalised, `query: `/`passage: ` prefixes) + FAISS `IndexFlatIP`. (3) `RerankRetriever`: the embedding top-10
  reordered by the cross-encoder `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (logit score).
- Choices and alternatives. Embedding: the brief offered FastText averages or a sentence encoder. FastText
  trained on this 689-token corpus would be near-useless (see Module 5), so I used a pretrained multilingual
  encoder. FAISS gives identical results to a numpy dot product at 142 vectors; it is used because the brief asked
  for it and to keep the code shaped like a real index, not because it is needed. Reranker vs reader: a
  cross-encoder reranks existing candidates; an extractive reader would pick answer spans, which these short
  answers do not need. The reranker is a generic multilingual MS MARCO model, not fine-tuned on this domain.
- Hits (`RetrievalHit` extends `Hit`): `question`, `answer`, `crop`, `origin`, `matched_terms` and `highlights`
  (`{field, start, end}` code-point offsets into the returned strings). Highlighting is lexical for every method:
  a query content word matches an entry word if equal, or if they share a stem of at least 4 code points covering
  75% of the shorter word (handles पत्तियों/पत्तियां; shorter words must match exactly). Embedding hits can
  legitimately show no highlight. Scores are on different scales (cosine, cosine, logit) and the response carries
  `score_kind`; the UI says not to compare them across methods. Embedding cosines are compressed into ~0.80-0.90
  (E5 characteristic), so only ranks are meaningful.
- Evaluation (`data/retrieval/eval_questions.jsonl`, 52 questions, tracked): `{id, query, gold_ids, type}`;
  `gold_ids` lists all acceptable answers (a fact can appear both in an advisory and in a seed Q&A) and a hit on
  any counts. Types: `lexical` 20, `paraphrase` 18, `keyword` 6, `hinglish` 8. `load_eval` fails loudly if a gold id
  is missing from the KB. Metrics (`app/nlp/retrieval_eval.py`): Recall@1/3/5, MRR (depth 10), latency mean/p50/p95
  per single query after one warm-up call, Recall/MRR per type, and failure cases (questions where any method
  missed rank 1, worst first, with each method's rank and top-3).
- Build (`python -m scripts.retrieval`): writes `kb.jsonl`, `models/retrieval/{faiss.index, meta.json,
  retrieval_metrics.json}`. The failure list is capped at 12 questions. `meta.json` stores the encoder/reranker ids and the KB's SHA-256; the runtime
  refuses an index whose hash differs from the KB (503 `RETRIEVAL_INVALID`) because misaligned ids would return
  wrong answers silently. Encoder and reranker are loaded from the Hugging Face cache by id, not copied
  (they are not fine-tuned). A failed dense stage is recorded in `method_errors`, and stale index files are
  deleted before every build.
- Runtime: `/retrieval/search` accepts `?method=` which overrides the body's `method`. Models load lazily behind a
  lock (the page fires three parallel requests) and are cached by mtime. `latency_ms` times only the search
  (loading happens before the timer). A category filter scans the whole FAISS index and filters afterwards;
  fine at this size, use an `IDSelector` or per-category indexes at scale. Errors: 503 `RETRIEVAL_NOT_BUILT |
  RETRIEVAL_DEPENDENCY_MISSING | RETRIEVAL_INVALID`.
- Contract changes: `RetrievalResponse.results` is `list[RetrievalHit]` and gained `score_kind`; new
  `POST /retrieval/metrics`. `mock/retrieval.py` still serves the 10 mock docs (the mock chat imports
  `search_docs`/`best_sentences`) and now also returns the new fields and a flagged sample metrics payload.
- `/evaluation/summary` is a new Module 2 contract. Its metrics are explicit sample values, not measurements
  of a trained model.

### Modules 10-11 (chat, mandi, schemes, summarizer)
- Chat (`app/nlp/chat.py`): `reply(req)` runs normalize, intent, NER, then one of three routes. A greeting
  shortcut skips every model. Every model stage degrades on a 503 instead of failing the chat (the trace records
  it): intent falls back MuRIL -> TF-IDF, NER falls back CRF -> gazetteer, retrieval falls back transformer ->
  embedding -> tfidf.
- Confidence. `intent_confidence` is the **minimum** of MuRIL's and TF-IDF's probability for the label MuRIL
  picks, because MuRIL alone is overconfident. Retrieval routes (disease / weather / general) are gated by
  retrieval evidence only, calibrated per method (transformer `sigmoid(logit/2)`, embedding `clip((cos-0.82)/0.08)`,
  tfidf `clip((s-0.15)/0.2)`), since a wrong intent label should not suppress a good passage. Price and scheme routes
  use intent confidence, and the scheme route multiplies in `clip(score/0.2)`. `CONFIDENCE_THRESHOLD = 0.5` was
  tuned on 13 probe queries; that is too few to call it calibrated.
- Reply text: the top passage is split into sentences and TextRank (query-biased, `SUMMARY_SENTENCES = 4`) picks the
  lines. This selects, it does not simplify, so "simple Hindi" depends on the knowledge base wording.
- Safety note: appended to `reply_hi` itself (so any client shows it) and also returned in `disclaimer`; the
  frontend only splits it out for styling.
- Price route: crop is found in the message text first (`mandi.find_crop`), then CRF entities, then history,
  because the CRF sometimes tags a state as CROP. No crop -> a `clarify` reply asking which crop.
- Follow-ups are objects `{text, action: ask|open_mandi|open_schemes|open_summarizer, params}`. Retrieval chips are
  related KB questions that pass the same evidence threshold, so a chip is always answerable.
- Mandi (`app/nlp/mandi.py`): tiers `live` -> `cache` -> `sample`. `DATA_GOV_API_KEY` is read from the environment
  only and is never written to the cache (tested). Live rows are appended to `data/mandi/cache.csv` (git-ignored),
  which is how a price history builds up: the API returns only the current day. Rows are aggregated per day across
  markets (min of mins, max of maxes, mean of modals); the window ends at the newest data, not today. The response
  carries `data_mode`, `markets` and `note` so sample data is never presented as real. `GET /mandi/options` serves
  the static crop/state lists.
- Schemes (`app/nlp/schemes.py`): each scheme becomes a pseudo-KB entry for the Module 9 `TfidfRetriever`
  (`question` = names + keywords, `answer` = benefit + eligibility + documents + how to apply); `MIN_SCORE = 0.13`.
  TF-IDF is lexical, so paraphrases such as "कर्ज" for credit can miss.
- Summarizer (`app/nlp/summarize.py`): TextRank = PageRank over a sentence-similarity graph. `extractive` uses word
  TF-IDF plus char n-gram TF-IDF; `embedding` uses the retrieval encoder's cosines, centred by subtracting the mean
  off-diagonal cosine (E5 cosines are all high). Topic-sensitive PageRank biases the teleport vector toward the query
  (used by chat); damping 0.85 means it is a nudge, not an override. `abstractive` was removed from the contract
  rather than faked: mT5-XLSum is ~2.3 GB and could not be run here.
- Contract changes: `ChatResponse.reply` -> `reply_hi` (+ `confidence`, `fallback`, `route`), `follow_ups` are objects;
  `MandiPriceRequest.district`; `MandiPriceResponse` + `district`, `data_mode`, `markets`, `note`; new
  `GET /mandi/options`; `SummaryMethod = extractive | embedding`; `SummarizeResponse` + char/word counts and
  `compression_ratio` is now `summary_words / original_words`; `SchemeCategory` + machinery, organic, pension.
  The mocks were updated to match.
- Chat calls the real sub-modules (intent, NER, retrieval, mandi, schemes) regardless of their own mock flags.

#### Module 12: evaluation report
- `app/nlp/evaluation_report.py` assembles one report from the artifacts each module already writes:
  `data/cleaned/stats.json`, `models/embeddings_meta.json` (+ saved vectors), `models/lm/lm_meta.json`,
  `models/ner/ner_metrics.json`, `models/intent/intent_metrics.json` and
  `models/retrieval/retrieval_metrics.json`. It calls the same module metric functions as the module pages
  (`corpus.stats`, `lm.perplexity`, `ner.metrics`, `intent.metrics`, `retrieval.metrics`), so numbers cannot
  drift; nothing is retrained or rescored.
- Missing artifacts are non-fatal: `build()` catches each module's `HTTPException`/error, records
  `module_errors[key] = "CODE: message"`, and returns `200` with that block `null` and `status="missing"`.
  `modules[].note` carries the rebuild command (for example `python -m scripts.embeddings`);
  `available_modules` / `missing_modules` summarize coverage. A report with only corpus data is a normal
  state, not a page failure.
- Blocks: `corpus`, `embeddings`, `lm`, `ner`, `intent`, `retrieval`. Status is `ok`, `partial` (a sub-model or
  method failed, e.g. a transformer error or retrieval `method_errors`), `missing` or the reserved `error`.
  An unreadable artifact is currently reported as `missing` plus a `module_errors` entry. The top-level
  `datasets`, `metrics`, `confusion`, `error_examples` and `summary_*` fields are flattened from whichever
  blocks exist, so the old page contract still works; `schema_version` is 2.
- Embedding sanity checks load the saved vectors and probe six crop/disease/pesticide/fertilizer words per
  model: top-5 same-category neighbour share (`probe_hit_rate`, random ≈ 0.25), FastText OOV subword fallback
  vs Word2Vec's empty OOV result, model/metadata presence and small-corpus warning. Failure to load the
  vectors is a `skip` check and makes the embeddings status `partial`, not a 500.
- Narrative: seven auto-written findings in Hindi and English (`coverage`, `corpus-scale`,
  `embedding-sanity`, `lm-perplexity`, `ner-f1`, `intent-accuracy`, `retrieval-quality`), each with a tone and
  concrete numbers; findings are omitted when their block is unavailable. Six limitations are always returned:
  `wrong-advice`, `data-bias`, `small-data`, `measurement`, `coverage`, `privacy`, with severity and category.
  Text adapts to the data (silver NER labels, small test sets, missing modules, script-style gaps, warnings).
- Mock evaluation (`mock/evaluation.py`) builds each module report from its mock responder and calls the same
  `assemble(...)`, findings, limitations and summary code, so the mock and real pages share one shape.

#### Module 13: integration and polish
- Review method: read every router/schema/mock against `docs/API.md`, then fuzzed all endpoints in mock and real
  mode (scratch artifacts) with blank, zero-width-only, punctuation-only, emoji, control-character, bidi-override,
  oversize, wrong-type and missing inputs plus empty bodies, bad JSON and bad query params. **No 500s were found**;
  the problems were consistency and input hygiene, fixed as below.
- Inconsistent shapes fixed:
  - Error bodies: 404s and module `ValueError`s returned a bare string while module errors returned
    `{code, message}`. Now one envelope everywhere (`app/errors.error_detail`): `ResourceNotFound` carries a code
    (`MANDI_CROP_UNKNOWN`, `MANDI_NO_DATA`, `CORPUS_SOURCE_UNKNOWN`), route 404/405 become `NOT_FOUND` /
    `METHOD_NOT_ALLOWED`, unhandled exceptions become JSON `500 INTERNAL_ERROR` (traceback logged, never returned).
  - `mock` flag: `SentencesResponse`, `AnnotationsResponse`, `SaveAnnotationsResponse` and `MandiOptionsResponse`
    lacked it although the contract says every response has one. Added (`false`), mirrored in `types.ts`.
  - Empty bodies: endpoints whose request fields are all optional returned 422 "Field required" without `{}`
    (a trap for `curl` and judges using Swagger). They now accept a missing body (`deps.body_or_default`).
- Validation: `schemas/common.visible_text(max)` replaces the bare `StringConstraints` for every free-text field
  (`QueryText`, `TextInput`, `LongText`, `ShortName`, chat turns, embedding words, mandi names). It strips C0
  controls, zero-width, soft hyphen and bidi controls, then requires at least one letter or digit. Before, a
  zero-width-only chat message passed validation and returned an internal `IntentRequest` validation dump as the
  422 message; punctuation-only and emoji-only text reached the models. `session_id` gained a safe-character
  pattern; `CorpusStatsRequest.source` a 100-character cap. `hindi_text.normalize` was deliberately not changed, so
  built artifacts and NER offsets are unaffected.
- `MAX_REQUEST_BYTES` (8 MiB) middleware rejects large `Content-Length` with 413 before reading the body. It is
  registered inside CORS so the 413 keeps CORS headers (tested). Chunked uploads without Content-Length are not
  covered; uvicorn/nginx limits apply (`client_max_body_size 10m` in nginx).
- `WARM_MODELS=true` runs a daemon thread at startup (FastAPI lifespan) with three independent steps: answer the demo
  query (chat pipeline), score it with all five LMs, and look up टमाटर's embedding neighbours. Mock modules are skipped;
  a failed step is logged, never raised, and does not stop the next one. Logging: root stays at WARNING, the app's `kisan.*` loggers follow `LOG_LEVEL`.
- Frontend `ApiError` now has `code` (from the envelope, `VALIDATION_ERROR` for 422 lists, else `HTTP_<status>`),
  and validation messages include the field (`message: Value error, ...`).
- Docker: lite backend image 737 MB, frontend 75 MB. The container runs as uid 1000; `PYTHONPATH=/app/backend:/app`
  so both `uvicorn app.main:app` (workdir `backend/`) and `python -m scripts.*` (workdir `/app`) work. pip retries
  and a 120 s timeout were added after the first build hit a PyPI read timeout. `full` installs CPU-only torch from
  the PyTorch index to avoid ~2 GB of CUDA wheels.
- Single-service deployment (added after the first Render deploy showed only the API root JSON): `SERVE_FRONTEND=true`
  mounts `app/frontend.SpaStaticFiles` over `FRONTEND_DIST` (default `frontend/dist`) at `/` after all API routes.
  Unknown GET paths fall back to `index.html`; anything under `/api` keeps the JSON 404 envelope (also for POST,
  which a plain catch-all GET route would have turned into a 405); `/assets/*` gets a 30-day immutable cache and
  `index.html` `no-cache`. Off by default, so dev, Docker/nginx and the tests are unchanged
  (`tests/test_frontend_serving.py`, 4 tests). Render recipe in the README; not yet verified on Render itself.
- Tooling: `scripts/demo_check.py` (stdlib only) runs the judges' flow against a live API and prints PASS/FAIL;
  `make train-lite | train-full | demo-check | docker-up | docker-train-lite`.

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
- Module 6's `/language-models` page: corpus warning banner and stat tiles (best test perplexity, split,
  vocabulary, test OOV rate); grouped train/val/test perplexity bars with a linear/log toggle; LSTM
  train/val loss curves with the best epoch marked; a model table; a next-word predictor (top-5 probability
  bars, click a bar to append the word, greedy continuation chips); and a sentence scorer that renders each
  token as a chip coloured green-to-red by log-probability (dashed border = OOV, `</s>` shown as a boundary).
- Module 7's `/ner` page has three tabs (selection persisted under `kisan.ner.tab`):
  - Annotate (`pages/ner/AnnotationTool.jsx`): sentences come from `/ner/sentences`. Selection is done by
    dragging over token chips, not the DOM Selection API, so spans always snap to token boundaries.
    Shortcuts: 1-8 label, Delete/Backspace remove, Enter accept + next, arrows navigate, G gazetteer prefill,
    Ctrl+Z undo (100-step stack), Ctrl+S save, Esc clear. Drafts persist in localStorage (`kisan.ner.drafts`);
    server annotations never overwrite unsaved local edits. Save sends only accepted, changed sentences.
    JSON export/import uses the format tag `kisan-ner-v1`. The progress bar targets 500 with a 300 marker.
  - Try NER (`pages/ner/TryNer.jsx`): `/ner/compare` drives a highlighted view of the chosen model, CRF vs
    transformer columns, an agreement badge and a per-token tag table with disagreements highlighted.
  - Metrics (`pages/ner/NerMetrics.jsx`): dataset tiles, micro P/R/F1 per model, grouped per-label F1 chart,
    per-label P/R/F1/support table and a row-normalised confusion-matrix heatmap with a model switch.
  - Shared: `pages/ner/labels.js` (labels, shortcut keys, colours) and `pages/ner/HighlightedText.jsx`.
- Module 8's `/intent` page: query box with model switch (TF-IDF + LR / MuRIL) and Devanagari, Hinglish and
  code-mixed example chips; the predicted intent with confidence; a probability bar chart over all five classes;
  and a "Model evaluation" section (`pages/intent/IntentMetrics.jsx`) with dataset tiles, a model table (accuracy,
  macro-F1, CV accuracy, accuracy per script style, errors), a confusion-matrix heatmap and per-class
  P/R/F1 for the selected model, and the misclassified-examples list. `components/ConfusionHeatmap.jsx` is the
  reusable heatmap (the NER metrics view still has its own copy; switch it over when next touched).
- Module 9's `/retrieval` page: one query box (results per method, category filter, example chips including a
  Hinglish one); three side-by-side columns (TF-IDF, Embedding + FAISS, Embedding + reranker), each with score,
  latency, `score_kind`, question and answer with matched words highlighted (`pages/retrieval/Highlighted.jsx`
  slices by the API's offsets, because JS `\b` does not understand Devanagari), badges and matched-term lists.
  The three searches run with `Promise.allSettled`, so one unavailable method shows its own error instead of
  blanking the page. Below: `pages/retrieval/RetrievalMetrics.jsx` with a warning banner, tiles, a method table
  (Recall@1/3/5, MRR, p50/p95 latency; best value per metric in bold), a grouped bar chart over the four metrics,
  Recall@1 by question type, and the failure-case list with each method's rank. The page was not opened in a browser.
- Module 10's `/chat` page (`pages/Chatbot.jsx`): bubbles, a typing indicator while `/chat` runs, and per answer
  entity chips (colours from `pages/ner/labels.js`), `SourceBadge` links, tappable follow-up chips and a collapsible
  "How I got this answer" panel (route, intent badge, answer and intent confidence bars with the threshold marked,
  entities, retrieved passages highlighted via `pages/retrieval/Highlighted.jsx`, trace). The safety note is styled
  as its own block. A greeting and the demo query ("टमाटर की पत्तियों पर काले धब्बे...") are one tap away.
  Follow-up chips with `action: ask` send the text; `open_*` navigate to `/services?tab=...` with router state.
- Voice (`hooks/useSpeech.js`): `useSpeechRecognition` uses `SpeechRecognition`/`webkitSpeechRecognition` with
  `lang = hi-IN`, `continuous = false` and interim results; the transcript fills the textbox so the user can fix it
  before sending. Chrome sends the audio to Google and Firefox has no support (the mic button is disabled with an explanatory note).
  `useSpeechSynthesis` reads replies aloud (a per-message button plus an auto-speak toggle). To swap in Whisper or
  AI4Bharat: keep the hook's return shape `{supported, listening, interim, error, start, stop}` and replace the
  internals with `MediaRecorder` -> a backend `/speech/transcribe` route (not built).
- Module 11's `/services` page (`pages/ServicesHub.jsx`): three tabs kept in the URL (`?tab=mandi|schemes|summarize`).
  Mandi: crop / state / district / market / days form, a data-mode banner (live, cache, sample), min / max / modal
  tiles, a trend chart (dots shown when the series is short), advisory, aggregated markets and chips that open the
  chatbot. Schemes: results with benefit, eligibility, documents, how to apply, an official link (or a note when
  none is verified) and an "ask the chatbot" button. Summarizer: method switch, summary, original-vs-summary
  length bars (words and characters) and the per-sentence score table. A hand-off effect applies `{crop,state}`,
  `{query}` or `{text}` from router state once and then clears it.
- Module 12's `/evaluation` page: a warning banner for mock/partial reports, summary and dataset tiles, six
  headline metric tiles (corpus tokens, embedding neighbour hit rate, best test perplexity, NER F1, intent
  accuracy, retrieval MRR), auto-written key findings with tones, a module coverage scorecard (status, source,
  build time, rebuild command), and per-module sections with a consistent Recharts style: corpus top terms,
  embedding probe hit rates and checks, LM train/val/test perplexity, NER per-model F1, intent accuracy/macro-F1
  and per-class bars, retrieval Recall/MRR/latency, plus failure examples and the limitations/ethics cards.
- Export as Markdown (`lib/evaluationMarkdown.js`) rebuilds the report client-side from the API response and
  downloads `kisan-sahayak-evaluation-YYYY-MM-DD.md`; Export as PDF calls `window.print()`. Print CSS hides the
  sidebar/top bar/page header chrome (`print-hidden`), switches a dark UI to the light palette, and restores
  the theme after `afterprint` (1.5 s fallback). No PDF library was added.
- Checked in headless Edge against the real backend: the demo query, the analysis panel, all three services tabs,
  and both chip hand-offs rendered with no page errors. Not tested: the microphone, speech synthesis, mobile layout
  and dark mode for these pages.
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
- [x] Module 6: Language models with real perplexity
  - [x] From-scratch interpolated Kneser-Ney (or add-k) unigram-4-gram models and a PyTorch LSTM on one
        80/10/10 split and shared vocabulary; `python -m scripts.lm` saves `models/lm/`
  - [x] Real `/lm/perplexity` (evaluation table + optional text scoring), `/lm/generate`, `/lm/score`
  - [x] Perplexity bar chart, next-word predictor with top-5 bars, per-token log-prob heatmap, LSTM loss curves
  - [x] Verified: see "Verification (Modules 6-7)"
- [x] Module 7: NER studio
  - [x] Seed gazetteer `data/gazetteer/agri_gazetteer.tsv` + dosage rule; `python -m scripts.ner silver`
  - [x] Annotation tool: drag-to-select, 8 labels, coloured highlights, undo, shortcuts, progress (300-500),
        save to `data/annotated` as spans JSONL + BIO JSONL + CoNLL, JSON export/import
  - [x] CRF (sklearn-crfsuite, prefix/suffix/shape/gazetteer/context features) and fine-tuned MuRIL with
        first-subword label alignment; per-label P/R/F1 + confusion matrix; both models saved
  - [x] Try NER (either model), side-by-side comparison, metrics table and confusion-matrix heatmap
  - [ ] Gold annotations: only silver gazetteer labels exist so far (see open TODOs)
- [x] Module 8: intent classification
  - [x] 200-query seed dataset (Devanagari / Hinglish / code-mixed, 40 per intent), stratified 80/20 split
  - [x] TF-IDF (word + char n-grams) + LogisticRegression baseline and fine-tuned MuRIL sequence classifier;
        `python -m scripts.intent` saves `models/intent/`
  - [x] Real `/intent/predict` (all-class probabilities) and `/intent/metrics`
  - [x] Query box, probability chart, metrics table, confusion matrix, misclassified list
  - [x] Verified: see "Verification (Module 8)"
- [x] Module 9: retrieval QA
  - [x] Knowledge base from cleaned advisories + KCC rows + a 105-entry hand-written seed (`data/cleaned/kb.jsonl`)
  - [x] Three retrievers behind one interface: TF-IDF (word + char), multilingual-e5-small + FAISS, cross-encoder
        rerank of the embedding top-10; `python -m scripts.retrieval` builds `models/retrieval/`
  - [x] 52-question Hindi/Hinglish evaluation set with gold ids; Recall@1/3/5, MRR, latency, per-type, failures
  - [x] Real `/retrieval/search?method=` and `/retrieval/metrics`
  - [x] Comparison page: three result columns with highlighted terms, metrics table, bar chart, failure cases
  - [x] Verified: see "Verification (Module 9)"
- [x] Module 10: Chatbot with the real pipeline
  - [x] `/chat` orchestration: normalize -> MuRIL/TF-IDF intent -> CRF NER -> route (retrieval | mandi | schemes) ->
        3-4 line Hindi reply -> safety note always appended; low-confidence fallback to the KVK message
  - [x] Response `{reply_hi, intent, entities, sources, confidence, follow_ups, disclaimer, ...}` plus `retrieved`, `trace`
  - [x] Chat page: bubbles, typing indicator, entity chips, source badges, tappable follow-up chips, collapsible
        "How I got this answer" panel, hi-IN voice input (Web Speech API) and read-aloud
  - [x] Verified: see "Verification (Modules 10-11)"
- [x] Module 11: Mandi / Schemes / Summarizer with real services
  - [x] Mandi: data.gov.in (`DATA_GOV_API_KEY`) -> cached CSV -> sample CSV; crop + state + district; trend chart,
        min/max/modal tiles, `data_mode` badge
  - [x] Schemes: 9 schemes in `data/schemes/schemes.jsonl` searched with the Module 9 TF-IDF retriever
  - [x] Summarizer: TextRank (word TF-IDF graph, or sentence-encoder graph); original vs summary length comparison
  - [x] `/services` page with three tabs, linked to the chatbot's follow-up chips in both directions
  - [ ] Live data.gov.in was never reached from this environment (see open TODOs)
- [x] Module 12: Evaluation Report with real metrics
  - [x] `/evaluation/summary` aggregates the six module artifacts at request time; missing artifacts return a
        200 partial report with rebuild commands instead of failing the page
  - [x] Auto-written bilingual findings, coverage scorecard, per-module charts/tables and failure examples
  - [x] Limitations/ethics section: wrong-advice risk, data bias/leakage, small data, measurement, coverage and privacy
  - [x] Export as Markdown (client-side) and PDF (browser print, print CSS, no new dependency)
  - [x] Verified: see "Verification (Module 12)"
- [x] Module 13: integration and polish
  - [x] Consistent API shapes: one `{code, message}` error envelope, `mock` on every response, optional empty bodies
  - [x] Input validation (visible-text rule, limits, session id pattern), global 500/404/405 handlers, 413 guard,
        startup warm-up
  - [x] pytest: segmentation, tokenization, intent, retrieval and API-convention tests (161 -> 318 passing)
  - [x] Dockerfiles (backend `ML=none|lite|full`, nginx frontend) + docker-compose, built and run end-to-end
  - [x] README rewritten (setup, data/model downloads, training, config, demo, tests, API conventions,
        screenshots checklist, troubleshooting); `docs/DEMO_SCRIPT.md`; `scripts/demo_check.py`
  - [ ] Screenshots themselves and a rehearsed timing of the demo script (needs a person and a browser)

_Module numbering changed after Module 3: Module 4 is now the full Corpus Analysis dashboard.
Module 5 is the trained Embeddings Explorer; the remaining page-specific real implementations
follow as Modules 6–12._

## Verification (Module 13)
- Environment: Windows 11, system Python 3.13 (FastAPI 0.143, pydantic 2.14, scikit-learn 1.9; no gensim, torch,
  crfsuite or faiss on the host), Node 24, Docker 29.9. No repo venv existed; the host tests used system
  Python. All real-mode artifacts were built in scratch directories via `DATA_DIR`/`MODEL_DIR`, so the repo's
  `models/` and `data/annotated/` were left empty.
- Backend: `cd backend; python -m pytest -q` -> **318 passed, 17 skipped, 1 xfailed** (was 161 passed, 17 skipped).
  New: `test_tokenization.py` (62 incl. parametrized cases and the xfail), `test_segmentation.py` (19),
  `test_api_errors.py` (44); `test_intent.py` +18 and `test_retrieval.py` +15 (demo query, script styles, determinism, validation, ranking invariants, category filter,
  highlight offsets, the Hinglish low-evidence fallback property). The 17 skips are unchanged (need gensim, torch,
  crfsuite, faiss); the xfail is the URL-tokenization TODO (strict, so fixing it turns the test red until the marker
  is removed). The 500-handler test caught a real bug while writing it: `log.exception` inside an exception
  handler logged `NoneType: None` instead of the traceback; fixed with `exc_info=exc`.
- Fuzz probe after the fixes: 0 unexpected statuses in mock and real mode; 63 invisible/punctuation/emoji inputs now
  get 422 before any model runs; every non-validation error body has a `code`.
- Frontend: `npm run typecheck` clean; `npm run build` succeeds (same Recharts chunk-size warning).
- Real pipeline, lite artifacts (TF-IDF intent, gazetteer or CRF NER, TF-IDF retrieval), demo query
  "टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?": route `retrieval`, intent disease 0.86, answer confidence
  1.00, entities टमाटर/CROP, पत्तियों/PLANT_PART, काले धब्बे/SYMPTOM, source KVK, safety note, follow-ups incl.
  `open_mandi`. Top hit `tamatar-jhulsa#1` (early blight, अगेती झुलसा); the late-blight Q&A `seed-013` is the first
  follow-up chip. The 4-line reply includes the sample advisory's NPK foliar-spray line (see risks).
  Cold first call ~2 s (intent pickle load ~2 s); warm ~50 ms.
- Docker: `docker compose build` -> backend `kisan-sahayak-backend:lite` 737 MB, frontend 75 MB. In-container training
  (corpus, embeddings, LM `--no-neural`, NER silver + CRF, intent `--no-transformer`, retrieval `--lexical-only`)
  reproduced the recorded numbers (intent 0.750, TF-IDF R@1 0.615 / MRR 0.692, 4-gram test PPL 10.78). Stack up:
  both services healthy, warm-up logged "done in 1.4 s"; through nginx on :8080 the demo chat returned 200 in 457 ms
  with CRF entities, `/health` showed 11/11 real modules, `/evaluation/summary` with no body 6/6 modules, the price
  chat routed to mandi, SPA deep links (`/chat`, `/services?tab=mandi`, `/evaluation`) served index.html.
  `ML=full` was **not** built here (multi-GB download).
- `scripts/demo_check.py` against a real-mode uvicorn: all checks PASS, "READY".
- **Not verified:** the UI in a browser after this module's changes (API-level only; the client change is additive),
  the `ML=full` image, Linux bind-mount permissions (documented `chown 1000`), and the demo timing with a person.

## Verification (Module 13, local full stack on Windows, 2026-12-10)
- Render's 512 MB instance cannot hold the transformer stack, so the team demos locally. Set up on the demo laptop:
  `backend\.venv` (Python 3.13) with torch 2.15 (CPU), transformers 5.27, faiss 1.16, gensim 4.4, scikit-learn 1.10;
  a git-ignored `.env` with `USE_MOCK=false`, `WARM_MODELS=true` (and a `DATA_GOV_API_KEY`). Without `.env` the
  backend defaults to mock mode, which is why the LM page once showed the hard-coded mock banner.
- Every artifact trained into `models/`, reproducing the recorded numbers: intent TF-IDF 0.750 / MuRIL 0.925; NER CRF
  1.000 (silver) / MuRIL 0.824; retrieval R@1 TF-IDF 0.615, embedding 0.769, reranker 0.750; LSTM test PPL 12.77.
- `pytest`: **339 passed, 0 skipped, 1 xfailed** with all ML packages (the 17 former skips now run).
  scikit-learn 1.10 emits FutureWarnings (`C` -> `alpha` in LogisticRegression; `average` default in 1.12).
- Real mode end-to-end: `demo_check.py` all PASS; warm-up 39.5 s; demo chat ~3 s warm (cross-encoder rerank on this
  CPU: ~2.5 s per query vs 169 ms recorded earlier on another machine); all three retrieval methods, MuRIL intent/NER,
  embedding summarizer and the LSTM loss curve served; evaluation report 6/6 modules `ok`.
- Live data.gov.in: timed out at 8 s and at 30 s from this network; the mandi module fell back to `sample` and said so.

## Larger LM/embedding corpus (2026-12-11)
- Problem: on the 689-token sample corpus the LM page showed "Small training corpus" (509 training tokens, 49/6/6
  split, vocabulary 79, test OOV 40.5%), and the 12.77 test perplexity came from 6 sentences.
- `scripts/corpus/fetch_wikipedia.py` (stdlib only) fetches plain-text extracts of Hindi Wikipedia farming articles
  (crops, pests, soil, inputs, schemes, weather; 88 search terms, `EXCLUDE_TITLES` drops homonyms such as कपासी बादल
  and ज्वार-भाटा) into `data/raw-input/wikipedia/` (git-ignored; CC BY-SA 4.0, URL + licence in each `.meta.json`).
  It backs off on HTTP 429 (Wikipedia rate-limited bursts) and resumes from what is on disk.
- Only the LMs and embeddings train on it, via `data/cleaned/lm_docs.jsonl` (= `docs.jsonl` + `wiki_docs.jsonl`).
  Retrieval, NER silver labels and the `/corpus` dashboard keep `docs.jsonl`, so the chat demo is unchanged
  (`demo_check` READY with the same reply). Make targets: `lm-corpus`, `train-lm-big`.
- Result: 90 articles + 10 samples = 100 docs, 4,258 sentences, 70,247 tokens. LM split 3,406/426/426, vocabulary
  3,457 (min-count 2), test OOV 11.1%, no warning. Test perplexity: unigram 335.9, bigram 107.1, trigram 100.9,
  4-gram 102.9 (train 3.8: overfits), LSTM 106.9 (best epoch 13 of 18). Not comparable with 12.77: different test
  set and a 44x larger vocabulary. Embeddings: 4,121 words (min-count 2, 20 epochs), no warning; FastText neighbours
  of टमाटर: लायकोपिन, सब्जी, कच्चे, नारंगी, पपीता. 4-gram generation from "टमाटर की पत्तियों पर" ->
  "पीली धारियां और पाउडर जैसा".
- Latency (warm / first call): chat 0.33 s / 1.2 s; LM endpoints 3-115 ms / up to 0.3 s; embedding neighbours 26 ms /
  1.7 s. Warm-up now also loads the LMs (0.2 s) and embeddings (1.0 s). A cold start after a long idle period took
  115 s (models re-read from disk) vs ~18-48 s otherwise: start the backend a few minutes before presenting.
- Mandi page "Could not load mandi prices · HTTP 404": the page offers 21 states and free-text district/market, but
  the sample CSV covers 6 states x 1 market. `mandi.price` now widens the filters (market -> district -> state ->
  all markets) and explains it in `note`; chat adds "<state> का भाव उपलब्ध नहीं था ..." when it widened. All 198
  crop x state choices return 200. After a failed live call (data.gov.in times out from the demo network after 8 s),
  live fetches pause for 30 minutes (`LIVE_COOLDOWN_S`), and warm-up makes that first attempt at startup, so
  price requests take ~11-31 ms instead of 8-10 s.
- Real mandi prices (2026-12-11): data.gov.in "timed out" only because it stalls requests with Python's default
  User-Agent; with a browser-style one it answers in ~1 s. Switched to the "Variety-wise Daily Market Prices"
  resource (35985678-..., full history; the old 9ef84268-... is only today's partial feed), whose field names are
  case-sensitive (`filters[Commodity]`, `sort[Arrival_Date]`; a lowercase sort key returns nothing). Paddy is
  `Paddy(Common)` since Nov 2025. `python -m scripts.mandi` prefetches 14 days x 9 crops x all states (~69k rows,
  27 states) into `data/mandi/cache.csv`; a crop with cache data from the last 3 days is served without a live call
  (~50-150 ms) and without warnings; live calls are remembered for 30 min per region. Zero/inconsistent rows are
  dropped; with >= 10 markets the min/max are the 10th/90th percentiles (all-India wheat ₹2,409-3,276, modal ₹2,762).
- Full feature check (108 calls through the Vite proxy, every page's initial inputs and presets): 108/108 OK, no
  mock, no 5xx. Fixes from reading the answers: chat answered PM-KUSUM for "पीएम-किसान योजना के लिए कैसे आवेदन करें?"
  (scheme search now boosts a scheme whose own name/keyword is in the query, plus English keywords for all nine);
  forecast questions get a new `weather` route pointing to IMD Meghdoot/Mausam instead of the generic fallback;
  the Chatbot, Retrieval and Services pages always showed a "mock" badge (`PageHeader` defaulted to `mock=true`);
  the evaluation summary now also states the 70,247-token LM/embedding corpus.
- Test fix: `test_mandi.py` and `test_chat.py` fixtures now ignore `.env` (`Settings.model_config["env_file"] = None`);
  a real `DATA_GOV_API_KEY` there made two tests call data.gov.in and time out. `pytest`: 339 passed, 1 xfailed.

## Module 13 review: remaining risks and quick wins
Risks, most serious first:
1. **Advice quality is bounded by hand-written data.** The KB seed, intent queries and eval questions were written
   by the team; the scheme facts and mandi parsing are from memory. All metrics overstate real-farmer performance.
   The evaluation page and demo script say so; real KCC data is the fix.
2. **Extracted answers can mix topics.** The demo reply includes "NPK 19:19:19 ... पत्तियों पर छिड़कें" because chat
   expands the top hit to neighbouring lines of the same advisory. Not wrong advice, but it invites a judge
   question (prepared answer in `docs/DEMO_SCRIPT.md`). Fix: chunk advisories into topic passages or restrict
   TextRank to the hit plus lines sharing its query terms.
3. **Hinglish retrieval** on the lite path has Recall@1 = 0; the bot falls back safely (tested) but cannot answer.
   The dense retriever reaches 0.25.
4. **NER has no gold labels and no LOCATION examples** (CRF tags पंजाब as CROP); NER metrics are circular silver scores.
5. **Confidence threshold** (0.5) was set on 13 probe queries; MuRIL probabilities are uncalibrated.
6. **Demo-day infrastructure:** first transformer load is 20-30 s without warm-up; Chrome speech recognition needs
   the network; `ML=full` needs ~2 GB of downloads (pre-fetch with the README command, then `HF_HUB_OFFLINE=1`).
7. **Security posture is demo-grade:** no auth or rate limiting; `/ner/annotations/save` writes to disk for anyone
   who can reach the API. Do not expose the backend publicly as is.
8. `docker-compose.yml` uses `env_file.required: false`, which needs Compose v2.24+; older Compose fails to parse it.
9. 500 responses from Starlette's outer error middleware carry no CORS headers; harmless behind the nginx/Vite
   proxies (same origin), visible only with a cross-origin frontend.

Quick wins (each under an hour):
- Chunk/filter the chat reply to the matched passage (risk 2).
- Add rate limiting (e.g. `slowapi`) and an `ANNOTATION_WRITE_ENABLED` flag that is off in compose (risk 7).
- Hybrid retrieval with reciprocal-rank fusion of TF-IDF and dense results (code already returns both rankings).
- Rule-based Hinglish → Devanagari transliteration for the ~200 crop/disease words in the gazetteer before retrieval.
- URL token rule in `hindi_text` (the strict xfail test is ready).
- Route-level code splitting (`React.lazy`) to cut the ~900 kB bundle; the evaluation and corpus pages are the heaviest.
- Switch `NerMetrics.jsx` to the shared `ConfusionHeatmap` component.
- A GitHub Actions workflow running pytest + `npm run build` (there is no CI and the folder is not a git repo yet).
- `/health` could list which artifacts exist per module, so `demo_check.py` can say exactly what to train.

## Verification (Module 12)
- Backend: `cd backend; python -m pytest -q` -> **161 passed, 17 skipped** (the skips need optional ML packages:
  gensim, torch, sklearn-crfsuite and faiss are not installed in this environment). New `tests/test_evaluation.py`
  covers the mock response shape, findings/limitations and their
  IDs, metrics/error examples, `include_examples=false`, a partial real report with only `stats.json`, and an
  all-missing real report (still `200`, six modules reported missing).
- Mock endpoint: `200`, `mock=true`, `available_modules=6`, all six blocks populated, 7 findings and 6
  limitations. Real mode with only `data/cleaned/stats.json`: `200`, `mock=false`, `1/6` measured, corpus `ok`,
  embeddings/LM/NER/intent/retrieval `missing`, no crash and rebuild commands in `modules[].note`.
- `npm run typecheck` and `npm run build` pass; build is ~898 kB (Recharts-heavy; see TODOs).
- Headless Edge smoke test:
  - Mock mode: the page rendered all six module sections, the summary/dataset tiles, 7 findings, coverage and the
    limitations cards; the English toggle rendered the English copy with no page error.
  - Real mode with only `stats.json`: the amber partial-report banner, `1/6` coverage, corpus section/chart and
    "missing" cards with rebuild commands rendered correctly; the summary now names the corpus counts instead of
    saying no metrics exist.
  - `--print-to-pdf` produced an 8-page PDF; text extraction showed the sidebar, top bar and page header were
    gone, so the print CSS hides the app chrome. The actual browser print dialog was not clicked.
- Markdown builder: a Node test against the mock response produced 12,292 English characters / 290 lines and
  11,447 Hindi characters, with the executive summary, key findings, limitations, module detail and failure
  sections present. The button calls the same function; the headless browser did not save the download, so the
  normal-browser save dialog still needs a manual check.
- **Not measurable here:** full real-mode metrics for embeddings, LM, NER, intent and retrieval, because no trained
  artifacts exist in this environment. Rerun the module scripts, then refresh `/evaluation`; the report reads the
  files at request time.

## Verification (Modules 10-11)
- Backend: 172 tests passed at the time (`cd backend; python -m pytest -q`). New: `test_mandi.py` (HTTP layer
  mocked, same-day cache overwrite, API key never written to the cache, tier fallback), `test_schemes.py`,
  `test_summarize.py` (TextRank properties, query bias), `test_chat.py` (intent, NER and retrieval stubbed: routing,
  fallback, disclaimer, history crop). These tests were added although tests are normally opt-in, to follow the
  repo's per-module convention.
- `npm run typecheck` and `npm run build` pass. Build is ~854 kB (Recharts-heavy; see TODOs).
- Real mode (`USE_MOCK=false`) in headless Edge: the demo query returned the late-blight advisory (route retrieval,
  answer confidence 97%, intent disease 86%) with entity chips (टमाटर, पत्तियों, काले धब्बे), the KVK source badge,
  the safety note and follow-up chips. "टमाटर का मंडी भाव देखें" opened `/services?tab=mandi` with the crop preset;
  "फसल बीमा योजना की जानकारी दीजिए" from the services page returned the PMFBY answer in the chat. The mandi tab
  showed the `sample` banner with the reason, the schemes tab the PMFBY card, the summarizer tab the length bars.
- 13 probe queries were used to set `CONFIDENCE_THRESHOLD`; that is a sanity check, not a calibration.
- **Not verified:** the live data.gov.in call (it timed out here without a key; response field names and the
  Agmarknet commodity/state spellings in `mandi.py` are from memory and the tests mock the HTTP layer); microphone
  and speech synthesis; the scheme facts (amounts, the PMFBY helpline 14447, subsidy percentages) which are written
  from memory of public descriptions.
- First chat request after startup takes ~20-30 s (intent model ~12 s, reranker ~6-14 s lazy loads). Warm the
  models at startup for production.

## Verification (Module 9)
- `python -m scripts.retrieval`: 142 KB entries (105 seed, 34 advisory lines, 3 KCC rows), 52 evaluation questions.
  CPU, single query after warm-up:

  | method | Recall@1 | Recall@3 | Recall@5 | MRR | p50 / p95 ms |
  |---|---|---|---|---|---|
  | TF-IDF | 0.615 | 0.731 | 0.769 | 0.692 | 1.2 / 1.6 |
  | Embedding + FAISS | 0.769 | 0.904 | 0.923 | 0.840 | 15.8 / 19.2 |
  | Embedding + reranker | 0.750 | 0.923 | 0.942 | 0.828 | 169 / 201 |

- By question type (Recall@1, TF-IDF / embedding / rerank): lexical (20) 0.90 / 0.95 / 0.95; paraphrase (18)
  0.56 / 0.72 / 0.72; keyword (6) 0.67 / 1.00 / 0.83; Hinglish (8) 0.00 / 0.25 / 0.25. TF-IDF fails on Hinglish
  because the KB is almost entirely Devanagari, so the query shares no words or character n-grams with it;
  for most of those queries its top result is `tamatar-jhulsa#3`, an advisory line that contains Latin text.
- What the numbers say, honestly: dense retrieval beats TF-IDF mainly on paraphrases and keyword queries
  (e.g. "एमएसपी क्या है" vs the KB's "MSP"). The reranker did **not** beat the embedding ranking on Recall@1 or MRR
  (compared per question it moved 5 questions to rank 1 - q22, q24, q38, q49, q50 - and pushed 6 off rank 1 -
  q25, q34, q36, q43, q45, q51), though it gained one question at Recall@3 and one more at @5. It costs about 10x the latency. A generic mMARCO cross-encoder is not tuned for
  this domain or for Hinglish; a domain fine-tune or a larger reranker (e.g. bge-reranker-v2-m3, 2.2 GB) is the
  obvious next experiment, not a conclusion from this data. With 52 questions one question is 1.9 points, so the
  embedding-vs-reranker gap at Recall@1 (one question) is noise.
- Bias to keep in mind: I wrote both the seed answers and the questions, so lexical overlap is likelier than with
  real farmer queries (TF-IDF's 0.90 on `lexical` questions is partly that). The seed is not real KCC data.
- Real API (`USE_MOCK_RETRIEVAL=false`, `HF_HUB_OFFLINE=1`, models from the cache): all three methods return
  highlighted hits; `?method=` overrides the body; a category filter works on every method; `/retrieval/metrics`
  -> 200. Missing KB/index -> 503 `RETRIEVAL_NOT_BUILT`; stale index -> 503 `RETRIEVAL_INVALID`.
- `cd backend; .\.venv\Scripts\python.exe -m pytest -q` -> **130 passed** (new `test_retrieval.py`, 14 tests with
  a hashed-bag-of-words fake encoder and a fake reranker, so they need no download; two contract cases added;
  the 501 test now uses `/chat`).
- `cd frontend; npm run typecheck` -> clean; `npm run build` -> succeeds. The page was not opened in a browser.

## Verification (Module 8)
- `python -m scripts.intent`: 200 queries -> 160 train / 40 test (8 per intent).
  TF-IDF + LR: accuracy **0.750**, macro-F1 0.737, 10 errors; 5-fold CV accuracy 0.760 +- 0.066.
  By style: Devanagari 0.88, Hinglish 0.56, code-mixed 0.50.
  MuRIL: accuracy **0.925**, macro-F1 0.924, 3 errors (Devanagari 0.92, Hinglish 1.00, code-mixed 0.83).
  Training took ~8 minutes on CPU, dominated by MuRIL.
- What the errors show: the baseline fails on romanised spellings it has not seen (e.g. "tana chedak keet",
  "pala padne") and on the catch-all `general` class. Both models send "helpline / call-centre number" queries
  to `scheme` (a labelling-boundary question, see TODOs). MuRIL is overconfident: its probability is 0.9998 on
  nearly every query, including wrong ones (0.98-1.00 on its three errors), so its confidence is not calibrated.
  The baseline's confidences are lower (0.31-0.63 on its errors).
- Real API (`USE_MOCK_INTENT=false`): six probe queries including Hinglish ("aaj tamatar ka rate kya hai") and
  code-mixed ("PM Kisan की next installment कब आएगी") were classified correctly by both models;
  "गेहूं की बुवाई कब करें" went to `general` (MuRIL) but `disease` at 0.34 (baseline).
  `/intent/metrics` -> 200. Untrained model dir -> 503 `INTENT_NOT_TRAINED`.
- `cd backend; .\.venv\Scripts\python.exe -m pytest -q` -> **116 passed** (new `test_intent.py`: seed-file
  checks, split, tokenizer, training on a temp dir, real predict/metrics, 503s, mock shapes).
- `cd frontend; npm run typecheck` -> clean; `npm run build` -> succeeds. The page was not opened in a browser.
- Caveat on every number above: the queries are hand-written by the project team and the test set has 40
  rows, so one error is 2.5 points and the MuRIL-vs-baseline gap is real but its size is uncertain.

## Verification (Modules 6-7)
- `python -m scripts.lm` on the sample corpus: 61 sentences -> 49/6/6 split, 509 training tokens,
  vocabulary 79, test OOV rate 40.5% (`small_corpus=true`). Train/val/test perplexity:
  unigram 28.90/17.12/19.83, bigram 7.87/10.92/11.87, trigram 4.26/10.61/11.17, fourgram 2.78/10.39/10.78,
  LSTM 6.06/11.17/12.77 (114,961 parameters, best epoch 24 of 29, early stopped).
  Perplexities are low partly because `<unk>` is frequent; the UI shows the OOV rate next to them.
- Real LM API (`USE_MOCK_LM=false`): `/lm/perplexity` 200 with all five models; `/lm/generate` with the 4-gram
  for "गेहूं की फसल में" -> top candidate रतुआ (p=0.454); `/lm/score` with the LSTM -> perplexity 7.23, 1 OOV.
- `python -m scripts.ner silver` -> 60 sentences, 70 entities (no LOCATION: the sample corpus contains none of
  the gazetteer's locations). `python -m scripts.ner train` on silver labels -> 48 train / 12 test:
  CRF micro P/R/F1 = 1.000/1.000/1.000. This is circular (the CRF sees the gazetteer as a feature and the
  labels came from the gazetteer) and is flagged in `ner_metrics.json.warning` and in the UI.
  MuRIL (20 epochs, CPU ~5 min): micro P/R/F1 = 0.824/0.824/0.824, token accuracy 0.974; training loss
  1.05 -> 0.0006, so it memorises the 48 training sentences. Before the LayerNorm fix the same data gave
  F1 0.000 (all `O`, token accuracy 0.885).
- Real NER API (`USE_MOCK_NER=false`): `/ner/predict` (CRF) on a test sentence found गेहूं CROP, पत्तियों
  PLANT_PART, पीला रतुआ DISEASE, "2 मि.ली. प्रति लीटर" DOSAGE and प्रोपिकोनाजोल PESTICIDE, but tagged पंजाब
  as CROP (score 0.39) because no LOCATION examples exist. `/ner/compare` on the same sentence: both models
  available, agreement 0.83; MuRIL skipped पंजाब but split "पीला रतुआ" into SYMPTOM + DISEASE.
  The test split holds only 17 entities, so per-label scores move by 0.33-0.5 per error.
  `/ner/sentences`, `/ner/metrics` -> 200.
- `cd backend; .\.venv\Scripts\python.exe -m pytest -q` -> **105 passed** (new `test_lm.py`, `test_ner.py`;
  contract cases for `/lm/generate`, `/lm/score`, `/ner/compare`, `/ner/metrics`).
- `cd frontend; npm run typecheck` -> clean; `npm run build` -> succeeds (bundle ~824 kB, chunk-size warning only).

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
Root: .env.example, .gitignore, .dockerignore, docker-compose.yml, Makefile, README.md, PROJECT_STATE.md,
docs/{API.md, DEMO_SCRIPT.md},
scripts/{run_backend.sh, run_frontend.sh, run_backend.ps1, run_frontend.ps1, demo_check.py},
scripts/corpus/{__init__.py, __main__.py, cli.py, encoding.py, metadata.py, cleaning.py, ingest.py,
  stats.py, paths.py, README.md},
scripts/embeddings/{__init__.py, __main__.py, train.py, README.md},
scripts/lm/{__init__.py, __main__.py, train.py}, scripts/ner/{__init__.py, __main__.py, train.py},
scripts/intent/{__init__.py, __main__.py, train.py}, scripts/retrieval/{__init__.py, __main__.py, train.py},
data/{raw,cleaned,annotated}/.gitkeep, data/samples/{README.md, kvk/*, icar/*, agmarknet/*, pib/*,
  wikipedia/*}, data/gazetteer/agri_gazetteer.tsv (tracked), data/intents/intent_seed.tsv (tracked),
data/retrieval/{kcc_seed.jsonl, eval_questions.jsonl} (tracked), data/cleaned/kb.jsonl (generated, git-ignored),
models/retrieval/{faiss.index, meta.json, retrieval_metrics.json} (git-ignored),
models/{.gitkeep, word2vec.model, fasttext.model, embeddings_meta.json},
models/lm/{unigram,bigram,trigram,fourgram}.pkl + lstm.pt + lm_meta.json,
models/ner/{crf.pkl, ner_metrics.json, transformer/},
models/intent/{tfidf_lr.pkl, intent_metrics.json, transformer/} (all git-ignored)

backend/: Dockerfile, requirements.txt, requirements-lite.txt, requirements-ml.txt, pytest.ini
backend/app/: __init__.py, config.py, errors.py, deps.py, main.py
backend/app/nlp/: __init__.py, hindi_text.py, corpus.py, lexicons.py, embeddings.py, ngram.py, neural_lm.py,
  lm.py, gazetteer.py, ner_data.py, ner_features.py, ner_eval.py, ner_transformer.py, ner.py,
  transformer_utils.py, intent_data.py, intent_transformer.py, intent.py, retrieval_kb.py, retrieval_transformer.py,
  retrieval_eval.py, retrieval.py, mandi.py, schemes.py, summarize.py, chat.py, evaluation_report.py
backend/app/schemas/: __init__.py, common.py, corpus.py, embeddings.py, lm.py, ner.py, intent.py, retrieval.py,
  chat.py, mandi.py, schemes.py, summarize.py, evaluation.py
backend/app/routers/: __init__.py, health.py, corpus.py, embeddings.py, lm.py, ner.py, intent.py, retrieval.py,
  chat.py, mandi.py, schemes.py, summarize.py, evaluation.py
backend/mock/: __init__.py, data.py, corpus.py, embeddings.py, lm.py, ner.py, intent.py, retrieval.py, chat.py,
  mandi.py, schemes.py, summarize.py, evaluation.py
backend/tests/: conftest.py, test_hindi_text.py, test_api_contracts.py, test_corpus_pipeline.py, test_embeddings.py,
  test_lm.py, test_ner.py, test_intent.py, test_retrieval.py, test_mandi.py, test_schemes.py, test_summarize.py,
  test_chat.py, test_evaluation.py, test_tokenization.py, test_segmentation.py, test_api_errors.py
data/schemes/schemes.jsonl, data/mandi/sample_prices.csv (tracked); data/mandi/cache.csv (generated, git-ignored)

frontend/: Dockerfile, nginx.conf, .dockerignore, package.json, vite.config.js (proxy /api to :8000), tailwind.config.js, postcss.config.js,
  tsconfig.json, index.html, public/favicon.svg
frontend/src/: main.jsx, App.jsx, index.css, i18n.js, vite-env.d.ts
frontend/src/api/: client.ts (typed fetch helpers, ApiError, VITE_API_BASE), types.ts (request/response contracts)
frontend/src/config/pages.js (9 pages: key, path, label, hi, phase, blurb)
frontend/src/context/PreferencesContext.jsx (theme/language/sidebar persistence)
frontend/src/hooks/useRequest.js, frontend/src/hooks/useSpeech.js (Web Speech recognition + synthesis)
frontend/src/lib/: chartTheme.js, cn.js, format.js, evaluationMarkdown.js
frontend/src/components/: Layout, Sidebar, TopBar, ApiStatus, PageHeader, Card, StatTile, DataTable, ChartCard,
  ChartTooltip, Loader, ErrorBanner, SourceBadge, Badge, Button, EmptyState, controls (.jsx)
frontend/src/pages/: CorpusAnalysis, EmbeddingsExplorer, LanguageModels, NerStudio, IntentClassifier,
  RetrievalComparison, Chatbot, ServicesHub, EvaluationReport (.jsx; API-backed views)
frontend/src/pages/ner/: labels.js, HighlightedText.jsx, AnnotationTool.jsx, TryNer.jsx, NerMetrics.jsx
frontend/src/pages/intent/: labels.js, IntentMetrics.jsx; frontend/src/components/ConfusionHeatmap.jsx
frontend/src/pages/retrieval/: methods.js, Highlighted.jsx, RetrievalMetrics.jsx

Routes: / redirects to /corpus; /corpus, /embeddings, /language-models, /ner, /intent, /retrieval, /chat, /services, /evaluation.

## API endpoints (all under /api/v1; see docs/API.md for JSON)
- GET  /health
- POST /corpus/stats          {category?, source?, top_n, remove_stopwords, ngram}
- POST /corpus/analyze        {filename, text, top_n, remove_stopwords, ngram}  (always real)
- POST /embeddings/neighbors  {word, model: word2vec|fasttext, top_k}
- POST /embeddings/analogy    {positive[], negative[], model: word2vec|fasttext, top_k}
- POST /embeddings/project    {model, method: pca|tsne, words?[], top_n}
- POST /embeddings/compare    {word, top_k}
- POST /lm/perplexity         {text?, models[]: unigram|bigram|trigram|fourgram|lstm}  (default all five)
- POST /lm/generate           {text, model, top_k, num_words}
- POST /lm/score              {text, model}
- POST /ner/predict           {text, model: crf|transformer}
- POST /ner/compare           {text}
- POST /ner/metrics           {}
- POST /ner/sentences         {offset, limit, only_unannotated}  (always real)
- POST /ner/annotations       {}                                 (always real)
- POST /ner/annotations/save  {annotations[], replace}           (always real)
- POST /intent/predict        {text, model: tfidf_lr|muril}  -> intent, confidence, scores for all 5 classes
- POST /intent/metrics        {}
- POST /retrieval/search      {query, method: tfidf|embedding|transformer, top_k, category?}  (`?method=` overrides the body)
- POST /retrieval/metrics     {}
- POST /chat                  {message, session_id?, history[]}
- GET  /mandi/options         -> {crops[], states[], live_enabled}
- POST /mandi/price           {crop, market?, state?, district?, days}  -> includes data_mode: live|cache|sample|mock
- POST /schemes/search        {query, category?, top_k}
- POST /summarize             {text, max_sentences, method: extractive|embedding}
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

Produced by Module 6 (language models, `models/lm/`):
- `*.pkl`: pickled `NGramLM` (order, vocab, smoothing, counts). `lstm.pt`: torch checkpoint with `config`,
  `itos` (`<pad>`, `<s>` + vocabulary), `state_dict`, `history`.
- `lm_meta.json`: `schema_version`, `trained_at`, `docs_path`, `params`, `corpus` (num_docs, num_sentences,
  train/val/test_sentences, train_tokens, vocab_size, test_oov_rate, small_corpus, warning), `evaluation`
  (per model: kind, order, smoothing, train/val/test perplexity, num_ngrams/num_params), `loss_curve`,
  `best_epoch`, `models` (file per model) and `neural_error`.

Produced by Module 7 (NER):
- Gazetteer (`data/gazetteer/agri_gazetteer.tsv`): `term<TAB>LABEL`, `#` comments; labels CROP, DISEASE,
  SYMPTOM, PLANT_PART, PESTICIDE, FERTILIZER, LOCATION.
- `data/annotated/ner_annotations.jsonl` (source of truth): {"id","doc_id","text","spans":[{"start","end",
  "label"}],"updated_at"} with code-point offsets into the normalized text. Silver files add `"silver": true`
  and live in `data/annotated/silver/`.
- `data/annotated/ner_bio.jsonl`: {"id","tokens":[...],"tags":[...]} (BIO over `hindi_text.tokenize`).
- `data/annotated/ner.conll`: `# id = <id>`, then `token<TAB>tag` per line, a blank line between sentences.
- Annotation-tool export: {"format":"kisan-ner-v1","exported_at","annotations":[...same records + "done"]}.
- `models/ner/crf.pkl` (pickled sklearn-crfsuite CRF), `models/ner/transformer/` (`save_pretrained` model +
  tokenizer, `config.base_model_name`), `models/ner/ner_metrics.json` (dataset, per-model micro/macro/
  per_label/confusion, transformer_error, warning, silver, labels).

Produced by Module 8 (intent):
- `data/intents/intent_seed.tsv`: `intent<TAB>style<TAB>query`, `#` comments; intent in
  disease|price|scheme|weather|general, style in dev|hin|mix.
- `models/intent/tfidf_lr.pkl` (pickled scikit-learn Pipeline; it references `app.nlp.intent_data.prepare` and
  `word_tokens`, so keep those names importable), `models/intent/transformer/` (`save_pretrained` model +
  tokenizer, `config.base_model_name`) and `models/intent/intent_metrics.json` (`dataset`, per-model `accuracy`,
  `macro_f1`, `per_class`, `confusion`, `misclassified`, `accuracy_by_style`, `cross_validation`,
  `transformer_error`, `warning`).

Produced by Module 9 (retrieval):
- `data/retrieval/kcc_seed.jsonl` (tracked): `{id, question, answer, crop|null, category, source, url|null}`, ids
  `seed-001`...; category in disease|price|scheme|weather|general. Illustrative, not real KCC data.
- `data/cleaned/kb.jsonl` (generated): `{id, question, answer, crop, category, source, url, origin: advisory|kcc|seed,
  doc_id}`; advisory ids are `<doc id>#<line number>`.
- `data/retrieval/eval_questions.jsonl` (tracked): `{id, query, gold_ids[], type: lexical|paraphrase|keyword|hinglish}`.
- `models/retrieval/faiss.index` (`faiss.write_index`, rows in KB order), `meta.json` (`encoder`, `reranker|null`,
  `kb_sha256`, `rerank_depth`, `built_at`) and `retrieval_metrics.json` (`kb`, `models`, `methods[]` with
  `recall_at_{1,3,5}`, `mrr`, `latency`, `by_type`, `failures[]`, `method_errors`, `warning`, `kb_sha256`).

Produced by Modules 10-11:
- `data/schemes/schemes.jsonl` (tracked): `{id, name_hi, name_en, ministry_hi, category, keywords[], benefit_hi,
  eligibility_hi[], documents_hi[], how_to_apply_hi, url|null}`. KCC has `url: null` (no verified scheme page).
- `data/mandi/sample_prices.csv` (tracked, illustrative): columns `state,district,market,commodity,variety,
  arrival_date,min_price,max_price,modal_price` (English Agmarknet-style names), one row per date/market/crop.
  `data/mandi/cache.csv` has the same columns and is appended from live fetches; the same-day row is overwritten.
- Chat has no stored data; `session_id` is a random id echoed back and nothing is persisted server-side.

Read by Module 12 (writes no new artifacts):
- `/evaluation/summary` reads `stats.json`, `embeddings_meta.json` (+ vectors), `lm_meta.json`, `ner_metrics.json`,
  `intent_metrics.json` and `retrieval_metrics.json` and returns the combined report.

Still planned:
- Mock retrieval docs: D001-D010 in backend/mock/data.py (doc_id, category, title, source{name,url}, text); used
  by the mock retrieval and the mock chat.

## How to run
- Docker (Module 13): `docker compose up -d --build` -> dashboard :8080, API :8000; then `make docker-train-lite`
  (or the `docker compose run` command in the README) and `python scripts/demo_check.py --base http://localhost:8080/api/v1`.
  `ML=full docker compose up -d --build` for the transformer stack.
- Local all-lite artifacts in one go: `make setup-lite train-lite`; demo preflight: `make demo-check`.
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
- Language models: `python -m scripts.lm` (or `make lm`; `--no-neural` skips PyTorch,
  `--smoothing addk --add-k 0.05` for add-k), then `USE_MOCK_LM=false`.
- NER: annotate on `/ner`, then `python -m scripts.ner train` (or `make ner`; `--no-transformer` for CRF only,
  `--transformer-model ai4bharat/indic-bert` to swap the encoder), then `USE_MOCK_NER=false`.
  For a pipeline smoke test without gold data: `python -m scripts.ner silver` and
  `python -m scripts.ner train --annotations data/annotated/silver/ner_annotations.jsonl`.
  The first transformer run downloads MuRIL (~950 MB) to the Hugging Face cache; CPU fine-tuning on 60
  sentences takes a few minutes.
- Intent: `python -m scripts.intent` (or `make intent`; `--no-transformer` for the baseline only,
  `--transformer-model ai4bharat/indic-bert` to swap the encoder), then `USE_MOCK_INTENT=false`. Edit
  `data/intents/intent_seed.tsv` to add queries and rerun; CPU training takes ~8 minutes with MuRIL.
- Retrieval: `python -m scripts.retrieval` (or `make retrieval`; `--lexical-only` skips the model downloads,
  `--encoder` / `--reranker` swap the Hugging Face ids), then `USE_MOCK_RETRIEVAL=false`. Needs `faiss-cpu`
  (in `requirements-ml.txt`); the first run downloads ~470 MB each for the encoder and the reranker. If
  `HF_HUB_OFFLINE=1` is set in your shell the first download fails; unset it once, then offline use works.
  Rerun after editing the seed, the eval file or `docs.jsonl`; the API rejects an index built from a different KB.
- Chat / mandi / schemes / summarizer: build the Module 7-9 models first, then `USE_MOCK=false` (or
  `USE_MOCK_CHAT/MANDI/SCHEMES/SUMMARIZE=false`). For live prices add `DATA_GOV_API_KEY=<key from data.gov.in>` to
  `.env`. If port 8000 is taken, run uvicorn on another port and start Vite with `VITE_API_BASE=http://127.0.0.1:<port>/api/v1`.
- Evaluation report: `USE_MOCK_EVALUATION=false` renders whatever artifacts exist; missing modules are listed
  with rebuild commands instead of failing the page. Build them with the module scripts above and refresh.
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
- Decide: add a PEST label, or keep DISEASE for diseases and pests? (The gazetteer currently files pests
  under DISEASE.)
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
- NER gold data: annotate 300-500 sentences in the NER studio and retrain. The sample corpus has only 60
  usable sentences, so this needs the real corpus first. Current NER metrics are silver (circular for the
  CRF), and there are no LOCATION examples, so neither model has learned LOCATION.
- The annotation tool loads at most 1000 sentences (`/ner/sentences` limit); add paging when the corpus grows.
- Language models: perplexities on the 509-token training set are illustrative and the 6-sentence test
  split is noisy. With more data, tune the KN discount on the validation set (or use modified KN with
  three discounts) and consider a GRU/2-layer LSTM; the generated text can contain `<num>` placeholders.
- MuRIL fine-tuning uses a fixed 80/20 split and the last epoch's weights (no validation-based early
  stopping); add a dev split and seqeval-style early stopping once gold data exists.
- Intent data: the 200 seed queries are hand-written and the test set is 40 rows. Replace or extend them with
  real farmer queries (KCC logs) before trusting any accuracy number. Decide where "helpline/contact number"
  and generic "how do I sow wheat" queries belong; both models disagree with the current `general` label on
  the helpline ones, which is a labelling question as much as a model error.
- Intent chat integration: done in Module 10 for the real chat (`app.nlp.intent`); the mock chat still uses the
  keyword classifier in `mock/intent.py`.
- Intent: the model is single-label, so multi-intent queries ("गेहूं का भाव और मौसम") get one label. MuRIL's
  probabilities are overconfident; calibrate (temperature scaling on a validation split) before using a
  confidence threshold to route to "general" or to a human. No validation split or early stopping yet.
- Retrieval data: replace `data/retrieval/kcc_seed.jsonl` with real Kisan Call Centre Q&A (same fields, or
  ingest them as CSV through the corpus pipeline, where they become `kcc` entries) and write the evaluation
  questions from real farmer queries. Until then the metrics reflect hand-written data (see Verification).
  Mandi/scheme service data still needs to be produced.
- Retrieval quality ideas, in order of expected value: hybrid retrieval (fuse TF-IDF and dense scores, e.g.
  reciprocal rank fusion) since TF-IDF wins on exact terms and dense wins on paraphrase; transliteration of
  Hinglish queries to Devanagari before retrieval (TF-IDF has Recall@1 = 0 on all 8 Hinglish questions); a stronger or
  fine-tuned reranker; chunking advisories into passages instead of one line per entry.
- Retrieval: the KB treats each advisory line as an independent answer, so a line like "रोग दिखते ही ... छिड़काव करें"
  loses the crop named only in the title; the title is repeated in every entry's question to compensate.
  `tamatar-jhulsa#3` is a deliberately noisy sample line (NPK, e-KYC, PM-KISAN mixed into a tomato advisory)
  that TF-IDF returns first for most Latin-script queries.
- Retrieval is wired into the real `/chat` (Module 10); the mock chat still uses `mock/retrieval.py`.
- The retrieval comparison page and its metrics were verified only through the typecheck, the build and API
  calls, not in a browser.
- Chat has no server-side session storage; the client sends the last 20 turns as `history`.
- Module 10-11 open items:
  - Live data.gov.in: get a key, run one real fetch, and check the field names in `_parse_row`, the resource id
    (`MANDI_RESOURCE_ID`, default `9ef84268-...`), the commodity names in `CROPS` and the state spellings in `STATES`
    (e.g. "NCT of Delhi", "Chattisgarh") against the live response. All are from memory. The district filter needs
    the English Agmarknet spelling.
  - Price trends need accumulated history: schedule a daily fetch (cron / APScheduler) so `cache.csv` fills up.
  - Verify the scheme facts in `data/schemes/schemes.jsonl` against the official portals, and find a scheme-specific
    KCC link (currently null).
  - Calibrate `CONFIDENCE_THRESHOLD` on a labelled set of real farmer queries (13 probe queries is not enough);
    consider temperature scaling for MuRIL.
  - Warm-up: done in Module 13 (`WARM_MODELS=true`, default in compose). Still open: a readiness flag in `/health`
    so a load balancer can wait for it.
  - Replies are extracted sentences, not rewritten simple Hindi. An abstractive path (mT5-XLSum, ~2.3 GB, or an LLM)
    would need a GPU or API budget and a faithfulness check; it was not built.
  - Scheme search is lexical (TF-IDF) and misses paraphrases; use the dense retriever or hybrid fusion.
  - Mic / TTS UI not tested in a real browser; add a Whisper / AI4Bharat `/speech/transcribe` route for browsers
    without the Web Speech API (Firefox) or when audio must not go to Google.
- Evaluation report: `models/` has no trained artifacts here, so real mode shows only the corpus section. Build the
  module artifacts, refresh `/evaluation` and check the reported numbers. The page and print CSS were smoke-tested
  in headless Edge, but the Markdown save dialog and the actual Print → Save as PDF flow still need a normal-browser
  check.
- Bundle is ~898 kB (Recharts-heavy); consider route-level code splitting before production.
- Python 3.10+ / Node 18+. Module 13 verified Python 3.13 (host) and 3.11 (Docker), Node 24 (host) and 20 (Docker).
- The project folder is not a git repository yet; initialise it before adding CI (see Module 13 quick wins).
