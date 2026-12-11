# Kisan Sahayak API contract (v0.1)

Base URL: `http://127.0.0.1:8000/api/v1` (the Vite dev server proxies `/api` to it).
All endpoints are `POST` with `Content-Type: application/json` and UTF-8 Hindi, except `GET /health` and
`GET /mandi/options`. Interactive docs: `http://127.0.0.1:8000/docs`.
Example arrays are shortened; field names and types are exact. Numbers in examples are illustrative.

## Conventions

- Every response except `/health` has `"mock": true|false`. It is `true` when served from `backend/mock/`; the
  always-real endpoints (`/corpus/analyze`, `/ner/sentences`, `/ner/annotations`, `/ner/annotations/save`,
  `/mandi/options`) always return `false`.
- Request bodies whose fields are all optional may be omitted (`/corpus/stats`, `/lm/perplexity`, `/ner/metrics`,
  `/ner/sentences`, `/ner/annotations`, `/intent/metrics`, `/retrieval/metrics`, `/evaluation/summary`).
- `intent` is one of `disease | price | scheme | weather | general`.
- Entity labels: `CROP | DISEASE | SYMPTOM | PLANT_PART | PESTICIDE | FERTILIZER | LOCATION | DOSAGE`.
  `DISEASE` also covers pests (for example माहू) for now. See the open decision in PROJECT_STATE.md.
- Free-text fields (`text`, `query`, `message`, `history[].content`, `word`, `crop`/`state`/`district`/`market`)
  are whitespace-stripped, have C0 control, zero-width and bidi-control characters removed, and must still contain
  at least one letter or digit; otherwise 422 (`"msg": "Value error, must contain at least one letter or digit"`).
  Length limits: query/message 1000, text 5000, summarizer text 20000, chat history turn 2000, names/words 60.
  `session_id` matches `^[A-Za-z0-9_.:-]{0,64}$`.
- Input text is then normalized by `app/nlp/hindi_text.normalize` (NFC, zero-width removal, Devanagari digits to
  ASCII, `|` to `।`). Responses that return offsets (`/ner/predict`) return the normalized `text`, and offsets refer
  to it.
- Errors. Request validation keeps FastAPI's list shape; **every other error** uses one envelope,
  `{"detail": {"code": "UPPER_SNAKE", "message": "...", ...extra}}`:
  - `422` request validation: `{"detail":[{"loc":["body","text"],"msg":"...","type":"..."}]}`
  - `422 INVALID_INPUT` a module rejected valid-looking input (e.g. text with no word tokens for `/lm/score`);
    module-specific 422s: `CORPUS_FILE_TYPE`, `CORPUS_TEXT_EMPTY`, `ANNOTATION_INVALID`,
    `EMBEDDINGS_PROJECTION_TOO_SMALL`
  - `404` unknown resource: `MANDI_CROP_UNKNOWN`, `MANDI_NO_DATA`, `CORPUS_SOURCE_UNKNOWN`; unknown route `NOT_FOUND`;
    `405 METHOD_NOT_ALLOWED`
  - `413 REQUEST_TOO_LARGE` (Content-Length above `MAX_REQUEST_BYTES`, default 8 MiB, with `limit`) and
    `413 CORPUS_TEXT_TOO_LARGE`
  - `501 NOT_IMPLEMENTED` real module not built and mock off: `{"code":"NOT_IMPLEMENTED","module":"ner","message":"..."}`
  - `503 <MODULE>_NOT_TRAINED | _NOT_BUILT | _DEPENDENCY_MISSING | _INVALID`: artifact or package missing; the
    message names the command that fixes it
  - `500 INTERNAL_ERROR` (unexpected exception) and `500 INTERNAL_SCHEMA_ERROR` (a module produced data that violates
    its own schema). The message is generic; the traceback is in the server log.
- Mock flags: `USE_MOCK` (global) and `USE_MOCK_<MODULE>` (override) where MODULE is one of
  CORPUS, EMBEDDINGS, LM, NER, INTENT, RETRIEVAL, CHAT, MANDI, SCHEMES, SUMMARIZE, EVALUATION.

---

## GET /health

Response
```json
{
  "status": "ok",
  "version": "0.1.0",
  "use_mock": true,
  "mock_modules": {"corpus": true, "embeddings": true, "lm": true, "ner": true, "intent": true,
                   "retrieval": true, "chat": true, "mandi": true, "schemes": true, "summarize": true,
                   "evaluation": true},
  "time": "2026-12-03T09:30:00+00:00"
}
```

## POST /corpus/stats

Request (all fields optional)
```json
{"category": "disease", "source": "KVK", "top_n": 10, "remove_stopwords": true, "ngram": 2}
```
`category`: intent label or null. `source`: a source label from `stats.json`
(for example `KVK | ICAR | कृषि मंत्रालय/PIB | Agmarknet | Wikipedia | KCC`) or null.
`top_n` 1-200 (default 20). `ngram` 2 or 3 (default 2).

With `USE_MOCK_CORPUS=false`, the endpoint reads `data/cleaned/stats.json`
(produced by `python -m scripts.corpus build`), applies the category/source
filters to its per-document records, and returns `"mock": false`. Missing or
invalid statistics return HTTP 503 with `detail.code` =
`CORPUS_NOT_BUILT | CORPUS_STATS_INVALID | CORPUS_STATS_INCOMPLETE`.

Response (arrays shortened; `word_frequency` carries the full vocabulary)
```json
{
  "schema_version": 1,
  "num_docs": 1248, "num_sentences": 17960, "num_tokens": 312480, "vocab_size": 14562,
  "hapax_count": 7903, "type_token_ratio": 0.0466,
  "avg_doc_len_tokens": 250.4, "avg_sentence_len_tokens": 17.4,
  "category_counts": {"disease": 412, "scheme": 236, "price": 198, "weather": 164, "general": 238},
  "source_counts": {"KVK": 521, "ICAR": 389, "कृषि मंत्रालय/PIB": 176, "Agmarknet": 162},
  "top_tokens": [{"item": "फसल", "count": 4120}, {"item": "किसान", "count": 2870}],
  "ngram": 2,
  "top_ngrams": [{"item": "प्रति हेक्टेयर", "count": 1480}, {"item": "मि.ली. प्रति", "count": 1102}],
  "zipf": [{"rank": 1, "freq": 14820}, {"rank": 10, "freq": 1410}],
  "word_frequency": [{"rank": 1, "item": "के", "count": 14820},
                     {"rank": 2, "item": "में", "count": 11230}],
  "coverage_curve": [
    {"target": 0.10, "types": 12, "tokens": 31248, "share": 0.10},
    {"target": 0.25, "types": 190, "tokens": 78120, "share": 0.25},
    {"target": 0.50, "types": 1750, "tokens": 156240, "share": 0.50},
    {"target": 0.90, "types": 9200, "tokens": 281232, "share": 0.90},
    {"target": 0.95, "types": 11800, "tokens": 296856, "share": 0.95}
  ],
  "doc_length_histogram": [{"lower": 0, "upper": 100, "count": 140}, {"lower": 100, "upper": 200, "count": 310}],
  "sentence_length_distribution": [{"lower": 1, "upper": 5, "count": 2155, "share": 0.12},
                                   {"lower": 6, "upper": 10, "count": 3951, "share": 0.22}],
  "sentence_length_summary": {"mean": 17.4, "median": 15.0, "p90": 31, "min": 1, "max": 96},
  "word_length_distribution": [{"lower": 1, "upper": 2, "count": 56246, "share": 0.18},
                               {"lower": 3, "upper": 4, "count": 96869, "share": 0.31}],
  "word_length_summary": {"mean": 4.6, "median": 4.0, "p90": 8, "min": 1, "max": 22},
  "script_share": {"devanagari": 0.912, "latin": 0.034, "numeric": 0.054},
  "token_script_share": {"devanagari": 0.902, "latin": 0.043, "numeric": 0.055},
  "english_or_codemixed_pct": 0.071,
  "numeric_token_pct": 0.083,
  "top_units": [{"item": "हेक्टेयर", "count": 1620}, {"item": "लीटर", "count": 1310}],
  "top_chemicals": [{"item": "प्रोपिकोनाज़ोल", "count": 420}, {"item": "मैंकोज़ेब", "count": 310}],
  "code_mixed_examples": ["NPK 19:19:19 का 5 ग्राम प्रति लीटर घोल बनाएं"],
  "generated_at": "2026-12-03T09:30:00+00:00",
  "mock": true
}
```

`script_share` is character-level; `token_script_share` classifies each word token as
Devanagari, Latin or numeric. `coverage_curve[].types` is the number of most frequent
types needed to reach `target` share of all tokens. Length `share` values are fractions
of the total (sentences or tokens). `word_frequency` is the full ranked vocabulary;
the example is shortened. The same contract is used for real data; only the values
and `mock` flag change. See [`scripts/corpus/README.md`](../scripts/corpus/README.md).

## POST /corpus/analyze

Analyse an uploaded plain-text file with the real corpus pipeline. This endpoint
always runs the real implementation, even when `USE_MOCK_CORPUS=true`, so the
dashboard upload works in both modes. Results are returned only; nothing is persisted.

Request
```json
{
  "filename": "advisory.txt",
  "text": "गेहूं में पीला रतुआ रोग है। प्रोपिकोनाज़ोल 1 मि.ली. प्रति लीटर पानी में छिड़कें।",
  "top_n": 20,
  "remove_stopwords": false,
  "ngram": 2
}
```
`filename` must end in `.txt` or `.md` (max 200 chars). `text` is the UTF-8 file
content, 1-2,000,000 characters. `top_n` 1-200, `ngram` 2 or 3. The response is the
same `CorpusStatsResponse` shown above with `num_docs: 1`, `source_counts:
{"Uploaded": 1}`, `category_counts: {"general": 1}`, `mock: false` and a fresh
`generated_at`.

Errors (in addition to normal 422 validation)
- `422 CORPUS_FILE_TYPE`: extension is not `.txt`/`.md`.
- `422 CORPUS_TEXT_EMPTY`: text is blank or has no word tokens.
- `413 CORPUS_TEXT_TOO_LARGE`: UTF-8 content exceeds 2 MB.

```json
{"detail": {"code": "CORPUS_FILE_TYPE", "message": "Only plain-text .txt or .md files can be analysed."}}
```

## Embeddings

Both models are trained by `python -m scripts.embeddings` on the same sentence stream from
`data/cleaned/docs.jsonl` and saved under `models/` (`word2vec.model`, `fasttext.model`,
`embeddings_meta.json`). Set `USE_MOCK_EMBEDDINGS=false` to serve them. Responses include a
`corpus` object with `num_docs`, `num_sentences`, `num_tokens`, `vocab_size`, `small_corpus` and
an optional `warning`; the sample corpus is small, so neighbours are illustrative.

### POST /embeddings/neighbors

Request
```json
{"word": "गेहूं", "model": "fasttext", "top_k": 5}
```
`model`: `word2vec | fasttext` (default fasttext). `top_k` 1-50 (default 10).

Response
```json
{
  "word": "गेहूं", "model": "fasttext", "in_vocab": true, "subword_fallback": false,
  "neighbors": [
    {"word": "धान", "score": 0.9373, "category": "crop"},
    {"word": "रोग", "score": 0.8034, "category": "disease"}
  ],
  "corpus": {"num_docs": 10, "num_sentences": 61, "num_tokens": 689,
             "vocab_size": 307, "small_corpus": true, "warning": "Small training corpus: ..."},
  "mock": false
}
```
`category` is `crop | disease | pesticide | other` and drives the scatter colours.
Out-of-vocabulary: word2vec returns `in_vocab:false` and no neighbors. fastText returns
`in_vocab:false, subword_fallback:true` with neighbors derived from character n-grams.

### POST /embeddings/analogy

Request
```json
{"positive": ["गेहूं", "धान"], "negative": ["सिंचाई"], "model": "fasttext", "top_k": 5}
```
`positive` 1-3 words, `negative` 0-3 words. The result is `positive[0] + positive[1] - negative[0]`
in vector space.

Response
```json
{
  "positive": ["गेहूं", "धान"], "negative": ["सिंचाई"], "model": "fasttext",
  "in_vocab": true, "subword_fallback": false,
  "results": [{"word": "सरसों", "score": 0.71, "category": "crop"}],
  "note": null,
  "corpus": {"num_docs": 10, "num_sentences": 61, "num_tokens": 689,
             "vocab_size": 307, "small_corpus": true, "warning": "Small training corpus: ..."},
  "mock": false
}
```
`note` explains why no result was produced (fewer than three words, Word2Vec OOV, or an
unusable vector space).

### POST /embeddings/project

Request
```json
{"model": "fasttext", "method": "pca", "words": [], "top_n": 200}
```
`method`: `pca | tsne` (default pca). `words` is an optional list (max 200) to project; when
empty the `top_n` most frequent training words are used (10-500, default 200). PCA needs at
least 3 usable words and t-SNE at least 5.

Response
```json
{
  "model": "fasttext", "method": "pca",
  "points": [{"word": "गेहूं", "x": -1.23, "y": 0.44, "category": "crop", "in_vocab": true}],
  "explained_variance": [0.083, 0.058],
  "categories": {"crop": 4, "disease": 8, "pesticide": 5, "other": 183},
  "skipped_words": [],
  "note": null,
  "corpus": {"num_docs": 10, "num_sentences": 61, "num_tokens": 689,
             "vocab_size": 307, "small_corpus": true, "warning": "Small training corpus: ..."},
  "mock": false
}
```
`explained_variance` is empty for t-SNE. `skipped_words` lists requested words with no vector
in the chosen model.

Errors
- `422 EMBEDDINGS_PROJECTION_TOO_SMALL`: fewer usable words than the method requires; detail
  includes `available`.
- `503 EMBEDDINGS_NOT_BUILT`: model files are missing; run the training script.
- `503 EMBEDDINGS_DEPENDENCY_MISSING`: gensim, numpy or scikit-learn is not installed.
- `503 EMBEDDINGS_INVALID`: a saved model could not be loaded.

### POST /embeddings/compare

Request
```json
{"word": "टमाटर", "top_k": 10}
```

Response
```json
{
  "word": "टमाटर",
  "models": [
    {"model": "fasttext", "in_vocab": true, "subword_fallback": false,
     "neighbors": [{"word": "आलू", "score": 0.80, "category": "crop"}]},
    {"model": "word2vec", "in_vocab": true, "subword_fallback": false,
     "neighbors": [{"word": "बैंगन", "score": 0.78, "category": "crop"}]}
  ],
  "overlap": ["आलू"],
  "overlap_pct": 0.05,
  "same_top": false,
  "note": null,
  "corpus": {"num_docs": 10, "num_sentences": 61, "num_tokens": 689,
             "vocab_size": 307, "small_corpus": true, "warning": "Small training corpus: ..."},
  "mock": false
}
```
`overlap_pct` is the Jaccard overlap of the two neighbour sets; `same_top` is true when both
models rank the same word first.

## Language models

`python -m scripts.lm` trains interpolated Kneser-Ney n-gram models (orders 1-4) and a one-layer LSTM on
`data/cleaned/docs.jsonl` with a sentence-level 80/10/10 train/val/test split (seed 42). Every model uses the
same vocabulary (training words seen at least `min_count` times, plus `<unk>` and `</s>`; numbers become `<num>`),
so their perplexities are directly comparable. Artifacts: `models/lm/{unigram,bigram,trigram,fourgram}.pkl`,
`models/lm/lstm.pt`, `models/lm/lm_meta.json`. Set `USE_MOCK_LM=false` to serve them.
Model names: `unigram | bigram | trigram | fourgram | lstm`. `log_prob` is the natural log.

### POST /lm/perplexity

Request
```json
{"text": "गेहूं की फसल में पीला रतुआ रोग लगा है।", "models": ["trigram", "lstm"]}
```
`text` is optional: without it only the stored evaluation table is returned. `models` defaults to all five.

Response
```json
{
  "text": "गेहूं की फसल में पीला रतुआ रोग लगा है।",
  "results": [
    {"model": "trigram", "metric": "perplexity", "perplexity": 18.2, "avg_log_prob": -2.9, "num_tokens": 9,
     "token_scores": [{"token": "गेहूं", "log_prob": -3.1, "oov": false, "boundary": false},
                      {"token": "</s>", "log_prob": -0.4, "oov": false, "boundary": true}]}
  ],
  "evaluation": [
    {"model": "trigram", "kind": "ngram", "order": 3, "smoothing": "interpolated Kneser-Ney (D=0.75)",
     "train_perplexity": 4.26, "val_perplexity": 10.61, "test_perplexity": 11.17, "num_ngrams": 745, "num_params": null},
    {"model": "lstm", "kind": "neural", "order": null, "smoothing": "LSTM 1x128, emb 64, dropout 0.3",
     "train_perplexity": 6.06, "val_perplexity": 11.17, "test_perplexity": 12.77, "num_ngrams": null, "num_params": 114961}
  ],
  "loss_curve": [{"epoch": 1, "train_loss": 4.3, "val_loss": 4.1, "val_perplexity": 60.3}],
  "best_epoch": 24,
  "corpus": {"num_sentences": 61, "train_sentences": 49, "val_sentences": 6, "test_sentences": 6,
             "train_tokens": 509, "vocab_size": 79, "test_oov_rate": 0.405, "small_corpus": true,
             "warning": "Small training corpus: ...", "trained_at": "2026-12-03T13:40:00+00:00"},
  "notes": [],
  "mock": false
}
```
Perplexity counts every word plus the final `</s>`. `oov` marks words mapped to `<unk>`; a high
`test_oov_rate` makes perplexities look low because `<unk>` is a frequent, easy-to-predict token.
`notes` lists requested models that could not be loaded (they are skipped, not fatal).

### POST /lm/generate

Request
```json
{"text": "गेहूं की फसल में", "model": "trigram", "top_k": 5, "num_words": 5}
```
`top_k` 1-20, `num_words` 0-30 (greedy continuation; 0 returns only candidates). The history is the
last sentence of the seed; a seed ending in `।`/`?`/`!` starts a fresh sentence.

Response
```json
{
  "seed": "गेहूं की फसल में", "model": "trigram", "context": ["फसल", "में"],
  "candidates": [{"token": "पीला", "prob": 0.21, "log_prob": -1.56}],
  "continuation": [{"token": "पीला", "prob": 0.21}, {"token": "रतुआ", "prob": 0.48}],
  "generated_text": "गेहूं की फसल में पीला रतुआ",
  "mock": false
}
```
`<unk>` is never offered as a candidate; the continuation stops at `</s>`.

### POST /lm/score

Request
```json
{"text": "गेहूं की फसल में पीला रतुआ रोग लगा है।", "model": "lstm"}
```

Response
```json
{
  "text": "गेहूं की फसल में पीला रतुआ रोग लगा है।", "model": "lstm",
  "tokens": [{"token": "गेहूं", "log_prob": -3.4, "oov": false, "boundary": false}],
  "perplexity": 14.7, "total_log_prob": -26.9, "avg_log_prob": -2.69, "num_tokens": 10, "num_oov": 1,
  "mock": false
}
```

Errors (all LM endpoints, real mode)
- `503 LM_NOT_TRAINED`: `models/lm/` or the requested model file is missing; run `python -m scripts.lm`.
- `503 LM_DEPENDENCY_MISSING`: the LSTM was requested but PyTorch is not installed.
- `503 LM_INVALID`: a saved model or `lm_meta.json` could not be read.
- `503 LM_MODEL_UNAVAILABLE`: the model was not produced by the last training run (e.g. `--no-neural`).

## NER

Two models are trained by `python -m scripts.ner train` on `data/annotated/ner_annotations.jsonl` (written
by the annotation endpoints below) with the same 80/20 split: a CRF (`models/ner/crf.pkl`) and a fine-tuned
transformer, MuRIL by default (`models/ner/transformer/`). Metrics go to `models/ner/ner_metrics.json`.
Set `USE_MOCK_NER=false` to serve them. `/ner/sentences` and the `/ner/annotations*` endpoints always use
the real corpus and files, even in mock mode.

Labels add `DOSAGE` (number + unit, e.g. `2 मि.ली. प्रति लीटर`). The UI shows `PLANT_PART` as "PART".

### POST /ner/predict

Request
```json
{"text": "पंजाब में गेहूं की पत्तियों पर पीला रतुआ दिख रहा है", "model": "crf"}
```
`model`: `crf | transformer` (default crf).

Response
```json
{
  "text": "पंजाब में गेहूं की पत्तियों पर पीला रतुआ दिख रहा है",
  "model": "crf", "model_name": "CRF (L-BFGS, c1=0.1, c2=0.1)",
  "tokens": ["पंजाब", "में", "गेहूं", "की", "पत्तियों", "पर", "पीला", "रतुआ", "दिख", "रहा", "है"],
  "tags": ["B-LOCATION", "O", "B-CROP", "O", "B-PLANT_PART", "O", "B-DISEASE", "I-DISEASE", "O", "O", "O"],
  "entities": [
    {"text": "पंजाब", "label": "LOCATION", "start": 0, "end": 5, "score": 0.93},
    {"text": "पीला रतुआ", "label": "DISEASE", "start": 35, "end": 44, "score": 0.93}
  ],
  "mock": true
}
```
`start`/`end` are Unicode code-point offsets into the returned (normalized) `text`; `end` is exclusive.
`score` is the mean per-token confidence over the entity: CRF marginal probabilities of the predicted tags,
or the transformer's softmax probability on each word's first subword.

### POST /ner/compare

Request `{"text": "..."}`. Runs both models on the same tokens.

Response
```json
{
  "text": "...", "tokens": ["पंजाब", "में", "..."],
  "outputs": [
    {"model": "crf", "model_name": "CRF (...)", "available": true, "tags": ["B-LOCATION", "O"], "entities": [], "error": null},
    {"model": "transformer", "model_name": null, "available": false, "tags": [], "entities": [],
     "error": "Transformer NER model is not trained ..."}
  ],
  "agreement": null,
  "mock": false
}
```
An untrained model is reported with `available:false` and `error` instead of failing the request.
`agreement` is the share of tokens with identical tags and is `null` unless both models ran.

### POST /ner/metrics

Request `{}`. Returns the stored evaluation from the last training run.
```json
{
  "trained_at": "2026-12-03T14:17:00+00:00", "silver": true,
  "dataset": {"num_sentences": 60, "train_sentences": 48, "test_sentences": 12, "num_entities": 70,
              "label_counts": {"CROP": 25}, "test_label_counts": {"CROP": 5}},
  "models": [
    {"model": "crf", "model_name": "CRF (...)", "micro": {"precision": 1.0, "recall": 1.0, "f1": 1.0},
     "macro_f1": 0.88, "token_accuracy": 1.0,
     "per_label": [{"label": "CROP", "precision": 1.0, "recall": 1.0, "f1": 1.0, "support": 5}],
     "confusion": {"labels": ["O", "CROP", "..."], "matrix": [[120, 0], [0, 5]]}}
  ],
  "transformer_error": null, "warning": "Trained and evaluated on silver gazetteer labels: ...",
  "mock": false
}
```
`per_label` is exact-match entity scoring (boundaries and label must both match). `confusion` is token level
over entity types (B-/I- collapsed); rows are gold labels, columns are predictions.

### POST /ner/sentences

Request `{"offset": 0, "limit": 50, "only_unannotated": false}` (`limit` ≤ 1000).

Response
```json
{
  "total": 61, "annotated": 12, "target_min": 300, "target_max": 500, "offset": 0,
  "sentences": [
    {"id": "kvk_wheat_rust:0", "doc_id": "kvk_wheat_rust", "source": "KVK", "category": "disease",
     "text": "गेहूं में पीला रतुआ ...",
     "tokens": [{"text": "गेहूं", "start": 0, "end": 5}],
     "suggestions": [{"start": 0, "end": 5, "label": "CROP"}],
     "annotation": null}
  ]
}
```
Sentence ids are `<doc_id>:<sentence index>`; sentences with fewer than three word tokens are skipped.
`suggestions` are gazetteer + dosage-rule pre-labels; `annotation` is the saved annotation, if any.

### POST /ner/annotations

Request `{}`. Response `{"total": 12, "annotations": [SentenceAnnotation], "label_counts": {"CROP": 9}}`.

### POST /ner/annotations/save

Request
```json
{
  "annotations": [
    {"id": "kvk_wheat_rust:0", "doc_id": "kvk_wheat_rust", "text": "गेहूं में पीला रतुआ ...",
     "spans": [{"start": 0, "end": 5, "label": "CROP"}, {"start": 10, "end": 19, "label": "DISEASE"}]}
  ],
  "replace": false
}
```
`replace:false` merges by sentence id; `true` replaces the whole file.

Response
```json
{"saved": 1, "total": 13, "label_counts": {"CROP": 10, "DISEASE": 6},
 "files": {"annotations": ".../data/annotated/ner_annotations.jsonl",
           "bio": ".../data/annotated/ner_bio.jsonl", "conll": ".../data/annotated/ner.conll"}}
```
Spans are character offsets into the normalized `text` and must start and end on token boundaries and must
not overlap; otherwise the request fails with `422 ANNOTATION_INVALID`. The BIO JSONL and CoNLL files are
regenerated from the span file on every save.

Errors (real mode)
- `503 NER_NOT_TRAINED`: the requested model or `ner_metrics.json` is missing; run `python -m scripts.ner train`.
- `503 NER_DEPENDENCY_MISSING`: sklearn-crfsuite or torch/transformers is not installed.
- `503 NER_INVALID`: a saved model could not be loaded.
- `503 CORPUS_NOT_BUILT`: `/ner/sentences` needs `data/cleaned/docs.jsonl`.

## Intent classification

`python -m scripts.intent` trains two classifiers on `data/intents/intent_seed.tsv` (200 hand-written queries,
40 per intent; styles `dev` = Devanagari, `hin` = Hinglish, `mix` = code-mixed) with one stratified 80/20
split: `tfidf_lr` (TF-IDF word 1-2-grams + character 2-4-grams, LogisticRegression) and `muril` (a fine-tuned
sequence classifier; `google/muril-base-cased` by default, `--transformer-model` swaps it). Artifacts:
`models/intent/{tfidf_lr.pkl, transformer/, intent_metrics.json}`. Set `USE_MOCK_INTENT=false` to serve them.
The `muril` contract name is kept even when another encoder is used; `model_name` reports the actual one.

### POST /intent/predict

Request
```json
{"text": "आज गेहूं का मंडी भाव क्या है", "model": "tfidf_lr"}
```
`model`: `tfidf_lr | muril` (default tfidf_lr).

Response
```json
{
  "text": "आज गेहूं का मंडी भाव क्या है", "model": "tfidf_lr",
  "model_name": "TF-IDF (word 1-2 + char 2-4) + LogisticRegression (C=10)",
  "intent": "price", "confidence": 0.7421,
  "scores": {"disease": 0.06, "price": 0.7421, "scheme": 0.07, "weather": 0.06, "general": 0.07},
  "matched_keywords": ["मंडी", "भाव", "गेहूं का"],
  "mock": false
}
```
`scores` has all five intents and sums to 1. `confidence` is the top score. `matched_keywords` (real mode) are the
word n-grams with the largest positive coefficient x TF-IDF weight for the predicted class; the `muril` model
returns `[]` because it has no word-level features. Mock mode still uses a keyword table.

### POST /intent/metrics

Request `{}`. Returns the stored evaluation from the last training run.
```json
{
  "trained_at": "2026-12-03T15:00:00+00:00",
  "dataset": {"num_examples": 200, "train_examples": 160, "test_examples": 40,
              "label_counts": {"disease": 40}, "style_counts": {"dev": 110, "hin": 45, "mix": 45},
              "test_label_counts": {"disease": 8}},
  "models": [
    {"model": "tfidf_lr", "model_name": "TF-IDF (...) + LogisticRegression (C=10)",
     "accuracy": 0.75, "macro_f1": 0.7368,
     "per_class": [{"label": "disease", "precision": 0.64, "recall": 0.88, "f1": 0.74, "support": 8}],
     "confusion": {"labels": ["disease", "price", "scheme", "weather", "general"], "matrix": [[7, 1, 0, 0, 0]]},
     "misclassified": [{"text": "...", "expected": "weather", "predicted": "price", "confidence": 0.47, "style": "hin"}],
     "accuracy_by_style": {"dev": 0.88, "hin": 0.56, "mix": 0.5},
     "cross_validation": {"folds": 5, "accuracy_mean": 0.76, "accuracy_std": 0.066, "macro_f1_mean": 0.753}}
  ],
  "transformer_error": null,
  "warning": "Seed dataset of 200 hand-written queries and a test split of 40: ...",
  "mock": false
}
```
`models` lists only models that were trained (`muril` is omitted when the transformer failed or was skipped;
`transformer_error` says why). `confusion` rows are true intents, columns predictions. `misclassified` holds the
test-set errors only. `cross_validation` is reported for `tfidf_lr` only.

Errors (real mode)
- `503 INTENT_NOT_TRAINED`: the requested model or `intent_metrics.json` is missing; run `python -m scripts.intent`.
- `503 INTENT_DEPENDENCY_MISSING`: scikit-learn or torch/transformers is not installed.
- `503 INTENT_INVALID`: a saved model or the metrics file could not be read.

## POST /retrieval/search

Request
```json
{"query": "गेहूं की पत्तियों पर पीली धारियां", "method": "tfidf", "top_k": 3, "category": null}
```
`method`: `tfidf | embedding | transformer` (default tfidf). `top_k` 1-20 (default 5). `category`: intent label or null.
A `?method=` query parameter (`POST /retrieval/search?method=embedding`) overrides `method` in the body.
`transformer` is the embedding top-10 reordered by a cross-encoder, so it never returns more than 10 results.

Response
```json
{
  "query": "गेहूं की पत्तियों पर पीली धारियां",
  "normalized_query": "गेहूं की पत्तियों पर पीली धारियां",
  "method": "tfidf",
  "results": [
    {"doc_id": "gehu-pila-ratua-35084b10#1", "rank": 1, "score": 0.509, "category": "disease",
     "title": "गेहूं में पीला रतुआ रोग का प्रकोप",
     "snippet": "गेहूं की पत्तियों पर पीली धारियां और पाउडर जैसा पदार्थ दिखाई देता है। ...",
     "question": "गेहूं में पीला रतुआ रोग का प्रकोप",
     "answer": "गेहूं की पत्तियों पर पीली धारियां और पाउडर जैसा पदार्थ दिखाई देता है। यह पीला रतुआ रोग है।",
     "crop": "गेहूं", "origin": "advisory",
     "matched_terms": ["गेहूं", "पत्तियों", "पीली", "धारियां"],
     "highlights": [{"field": "question", "start": 0, "end": 5}, {"field": "answer", "start": 0, "end": 5}],
     "source": {"name": "KVK", "title": "गेहूं में पीला रतुआ रोग का प्रकोप", "url": null,
                "doc_id": "gehu-pila-ratua-35084b10#1"}}
  ],
  "latency_ms": 1.5,
  "score_kind": "cosine (mean of word and char TF-IDF)",
  "mock": false
}
```
`doc_id` is the knowledge-base entry id: `seed-NNN` for hand-written Q&A, a document id for KCC rows, and
`<document id>#<line>` for one line of an advisory. `highlights` are code-point offsets into the returned
`question` or `answer` (lexical matches, so embedding hits may have none). `score` is on a different scale per
method (`score_kind`): compare ranks across methods, not scores. `latency_ms` times the search only. In mock mode
the results come from the 10 mock documents and `latency_ms` is a fixed simulated figure per method.

Errors (real mode)
- `503 RETRIEVAL_NOT_BUILT`: `data/cleaned/kb.jsonl` or the embedding index is missing, or no reranker was built;
  run `python -m scripts.retrieval`.
- `503 RETRIEVAL_DEPENDENCY_MISSING`: scikit-learn, faiss-cpu or torch/transformers is not installed.
- `503 RETRIEVAL_INVALID`: the KB, index or encoder could not be read, or the index was built from a different KB.

## POST /retrieval/metrics

Request: `{}`

Response (abridged)
```json
{
  "built_at": "2026-12-03T15:28:36+00:00",
  "kb": {"num_entries": 142, "by_origin": {"seed": 105, "advisory": 34, "kcc": 3},
         "by_category": {"disease": 53, "price": 19, "scheme": 26, "weather": 17, "general": 27},
         "eval_questions": 52, "eval_by_type": {"lexical": 20, "paraphrase": 18, "keyword": 6, "hinglish": 8}},
  "models": {"encoder": "intfloat/multilingual-e5-small", "reranker": "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
             "embedding_dim": 384, "index": "FAISS IndexFlatIP (exact)", "rerank_depth": 10},
  "methods": [
    {"method": "tfidf", "label": "TF-IDF (word + char n-gram)", "description": "...", "n": 52,
     "recall_at_1": 0.615, "recall_at_3": 0.731, "recall_at_5": 0.769, "mrr": 0.692,
     "latency": {"mean_ms": 1.3, "p50_ms": 1.2, "p95_ms": 1.6},
     "by_type": {"lexical": {"n": 20, "recall_at_1": 0.9, "recall_at_3": 1.0, "recall_at_5": 1.0, "mrr": 0.95}}}
  ],
  "failures": [{"id": "q46", "query": "dhan me jhonka rog kaise roke", "type": "hinglish",
                "gold": [{"id": "seed-006", "question": "...", "answer": "..."}],
                "outcomes": [{"method": "tfidf", "rank": null,
                              "top": [{"id": "...", "question": "...", "score": 0.03, "is_gold": false}]}]}],
  "method_errors": {}, "warning": "...", "mock": false
}
```
`methods` lists only the methods that were built; the reason a method is missing is in `method_errors`.
`failures` holds at most 12 questions where some method missed rank 1, worst first; `rank` is the position of the
first acceptable answer, or null if it was not in the top 10. `warning` is appended with a staleness note if the KB
changed after the metrics were computed. Errors: `503 RETRIEVAL_NOT_BUILT | RETRIEVAL_INVALID`. In mock mode the
payload is clearly marked sample data.

## POST /chat

Orchestration: normalize -> intent (MuRIL, TF-IDF fallback) -> NER (CRF, gazetteer fallback) -> route -> a 3-4 line
Hindi reply -> safety note. Routes: disease / weather / general -> retrieval, price -> mandi, scheme -> scheme search.
A greeting skips every model.

Request
```json
{
  "message": "टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?",
  "session_id": null,
  "history": [{"role": "user", "content": "नमस्ते"}, {"role": "assistant", "content": "नमस्ते! मैं किसान सहायक हूं।"}]
}
```
`history` has at most 20 turns; `role` is `user | assistant`. `session_id` is null on the first turn. History is used
only to recover a crop the current message does not name.

Response
```json
{
  "session_id": "a1b2c3d4e5f6",
  "reply_hi": "यह पछेती झुलसा रोग है ...\nसंक्रमित पौधे हटाएं ...\n\nसुरक्षा सूचना: किसी भी कीटनाशक या दवा की मात्रा प्रयोग से पहले अपने नजदीकी KVK या कृषि अधिकारी से अवश्य पुष्टि करें ...",
  "intent": "disease", "intent_confidence": 0.86, "confidence": 0.97, "fallback": false, "route": "retrieval",
  "entities": [{"text": "टमाटर", "label": "CROP", "start": 0, "end": 5, "score": 0.93}],
  "sources": [{"name": "KVK", "title": "...", "url": null, "doc_id": "SEED-013"}],
  "retrieved": [{"doc_id": "SEED-013", "rank": 1, "score": 0.91, "category": "disease", "title": "...", "snippet": "...",
                 "source": {"name": "KVK", "title": "...", "url": null, "doc_id": "SEED-013"}}],
  "follow_ups": [
    {"text": "टमाटर में अगेती झुलसा रोग", "action": "ask", "params": {}},
    {"text": "टमाटर का मंडी भाव देखें", "action": "open_mandi", "params": {"crop": "टमाटर"}}
  ],
  "disclaimer": "सुरक्षा सूचना: ...",
  "trace": [{"step": "normalize", "summary": "NFC, zero-width removed", "latency_ms": 0.4},
            {"step": "intent", "summary": "disease (0.86)", "latency_ms": 1.2}],
  "mock": false
}
```
- `reply_hi` always ends with the pesticide-dosage safety note; `disclaimer` repeats the same note so clients can
  style it separately.
- `intent_confidence` is the **minimum** of the two intent models' probability for the chosen label (MuRIL alone is
  overconfident). `confidence` is retrieval evidence for retrieval routes, intent confidence for the price route,
  and intent confidence combined with the scheme score for the scheme route.
- `confidence < 0.5` returns `fallback: true`, `route: "fallback"` and a reply starting
  "मुझे पक्का नहीं पता, कृपया अपने नजदीकी KVK से संपर्क करें". The 0.5 threshold was tuned on 13 probe queries.
- `follow_ups[].action`: `ask` sends `text` as the next message; `open_mandi | open_schemes | open_summarizer`
  deep-link to the Mandi / Schemes / Summarizer page (`params` pre-fills it: `{crop, state}`, `{query}`, `{text}`).
- `route`: `retrieval | mandi | schemes | greeting | clarify | fallback`. `clarify` is a price question without a crop, or a scheme question that matched no scheme.
- Intent, NER and retrieval stages that return 503 are skipped (the trace says so); the chat itself does not fail.

## GET /mandi/options

Response
```json
{"crops": [{"hi": "गेहूं", "en": "Wheat"}], "states": [{"hi": "हरियाणा", "en": "Haryana"}], "live_enabled": false, "mock": false}
```
Static lists used to fill the form. `live_enabled` is true only when `DATA_GOV_API_KEY` is set.

## POST /mandi/price

Request
```json
{"crop": "गेहूं", "market": null, "state": "हरियाणा", "district": null, "days": 7}
```
`crop` accepts a Hindi or English name (wheat, tomato, ...). `state` is a Hindi or English name or null for all
states. `district` and `market` are matched case-insensitively as substrings, so use the spelling Agmarknet uses
(English). `days` 1-90 (default 7).

Response
```json
{
  "crop": "wheat", "crop_hi": "गेहूं", "market": "6 मंडियों का औसत", "state": "कई राज्य", "district": null,
  "unit": "₹/क्विंटल",
  "latest": {"date": "2026-12-01", "min_price": 2295, "max_price": 2819, "modal_price": 2529},
  "series": [{"date": "2026-11-25", "min_price": 2300, "max_price": 2810, "modal_price": 2521},
             {"date": "2026-12-01", "min_price": 2295, "max_price": 2819, "modal_price": 2529}],
  "trend": "stable", "change_pct": 0.32,
  "advisory_hi": "भाव लगभग स्थिर हैं। बिक्री से पहले अपनी नजदीकी मंडी में भाव की पुष्टि कर लें।",
  "source": {"name": "नमूना डेटा (उदाहरण, असली भाव नहीं)", "url": null},
  "data_mode": "sample",
  "markets": ["Azadpur", "Indore", "Karnal", "Lucknow", "Ludhiana", "Nashik"],
  "note": "DATA_GOV_API_KEY is not set, so live prices were not requested.",
  "mock": false
}
```
Data tiers, tried in order: `live` (data.gov.in with `DATA_GOV_API_KEY`) -> `cache` (`data/mandi/cache.csv`, filled by
earlier live fetches) -> `sample` (`data/mandi/sample_prices.csv`, illustrative numbers). `mock` is the mock module.
`note` says why live data was not used. Rows are aggregated per day across markets: min of mins, max of maxes,
mean of modals. The live API returns only the current day, so a trend appears only after several days of fetches
have accumulated in the cache. The window ends at the newest data available, not at today's date.
`trend` is `up | down | stable` (change over the window greater than +1.5%, below -1.5%, otherwise stable).
Unknown crop returns 404 `MANDI_CROP_UNKNOWN`. If no rows match the place filters, the search widens step by step
(drop `market`, then `district`, then `state`) and `note` names the dropped filters, e.g. "No prices found for state
'राजस्थान'; showing the average of all available markets instead." `MANDI_NO_DATA` (404) is left only for a known
crop with no rows anywhere. After a failed live call, live fetches pause for 30 minutes (`note` says so), so requests
do not each wait for the data.gov.in timeout.

## POST /schemes/search

Request
```json
{"query": "फसल बीमा", "category": null, "top_k": 3}
```
`category`: `income_support | insurance | credit | energy | soil | irrigation | machinery | organic | pension` or
null. `top_k` 1-10 (default 3). Search is the Module 9 TF-IDF retriever over `data/schemes/schemes.jsonl`; results
scoring below 0.13 are dropped, so an unrelated query returns an empty list.

Response
```json
{
  "query": "फसल बीमा",
  "results": [{
    "id": "PMFBY", "name_hi": "प्रधानमंत्री फसल बीमा योजना", "name_en": "PM Fasal Bima Yojana",
    "ministry_hi": "कृषि एवं किसान कल्याण मंत्रालय", "category": "insurance",
    "benefit_hi": "प्राकृतिक आपदा, कीट और रोग से फसल नुकसान पर बीमा सुरक्षा।",
    "eligibility_hi": ["अधिसूचित क्षेत्र में अधिसूचित फसल उगाने वाले किसान"],
    "documents_hi": ["आधार कार्ड", "बैंक खाता विवरण"],
    "how_to_apply_hi": "बैंक, CSC केंद्र या pmfby.gov.in के माध्यम से आवेदन करें।",
    "url": "https://pmfby.gov.in/", "score": 0.3
  }],
  "mock": false
}
```
`url` is null when no scheme-specific official page could be verified (currently KCC). Scheme details are
summaries written from public descriptions and must be re-checked against the official portal before use.

## POST /summarize

Request
```json
{"text": "गेहूं की फसल में पीला रतुआ रोग होने पर पत्तियों पर पीली धारियां दिखाई देती हैं। ...", "max_sentences": 2, "method": "extractive"}
```
`max_sentences` 1-10 (default 3). `method`: `extractive | embedding` (default extractive). `text` up to 20000
characters. Both methods are TextRank (PageRank over a sentence-similarity graph): `extractive` builds the graph
from word + char n-gram TF-IDF, `embedding` from multilingual sentence-encoder cosines. Neither generates text, so
the summary is the original sentences in their original order. `embedding` returns 503 if the retrieval index (and so the encoder) was never built.

Response
```json
{
  "summary": "गेहूं की फसल में पीला रतुआ रोग होने पर पत्तियों पर पीली धारियां दिखाई देती हैं। ...",
  "method": "extractive",
  "sentences": [{"index": 0, "text": "गेहूं की फसल में ...।", "score": 1.0, "selected": true},
                {"index": 1, "text": "ठंडा और नम मौसम ...।", "score": 0.41, "selected": false}],
  "num_sentences_in": 5, "num_sentences_out": 2,
  "original_chars": 326, "summary_chars": 185, "original_words": 67, "summary_words": 38,
  "compression_ratio": 0.567,
  "note": null, "mock": false
}
```
`compression_ratio` is `summary_words / original_words`.

## POST /evaluation/summary

Module 12's report. It reads the artifacts each module already writes; nothing is retrained or rescored, so the
numbers match the module pages. A missing artifact does not fail the request: the endpoint returns `200` with a
partial report, and the missing module carries the rebuild command in `modules[].note` (also listed in
`module_errors`). Artifacts read:

- `data/cleaned/stats.json` — corpus
- `models/embeddings_meta.json` + the saved FastText/Word2Vec vectors — embeddings
- `models/lm/lm_meta.json` — language models
- `models/ner/ner_metrics.json` — NER
- `models/intent/intent_metrics.json` — intent
- `models/retrieval/retrieval_metrics.json` — retrieval

Request
```json
{"include_examples": true}
```
`include_examples: false` omits `error_examples` (otherwise up to eight wrong-intent and retrieval failures).
The request works in mock mode too; mock values are illustrative, not measurements.

Response (abridged)
```json
{
  "generated_at": "2026-12-09T09:30:00+00:00",
  "schema_version": 2,
  "mock": false,
  "modules": [
    {"key": "corpus", "label_hi": "कॉर्पस", "label_en": "Corpus", "status": "ok",
     "source": "data/cleaned/stats.json", "generated_at": "2026-12-08T18:10:00+00:00",
     "note_hi": null, "note_en": null},
    {"key": "embeddings", "label_hi": "एम्बेडिंग", "label_en": "Embeddings", "status": "missing",
     "source": null, "generated_at": null,
     "note_hi": "FastText और Word2Vec के लिए `python -m scripts.embeddings` चलाएँ।",
     "note_en": "Run `python -m scripts.embeddings` to train FastText and Word2Vec."}
  ],
  "available_modules": 1,
  "missing_modules": ["Embeddings", "Language models", "NER", "Intent classification", "Retrieval"],
  "module_errors": {
    "embeddings": "EMBEDDINGS_NOT_BUILT: Embedding metadata is missing. Run `python -m scripts.embeddings`."
  },
  "corpus": {
    "status": "ok", "source": "data/cleaned/stats.json", "generated_at": "2026-12-08T18:10:00+00:00",
    "warning": null, "num_docs": 10, "num_sentences": 61, "num_tokens": 689, "vocab_size": 283,
    "hapax_count": 153, "type_token_ratio": 0.41, "avg_doc_len_tokens": 68.9,
    "avg_sentence_len_tokens": 11.3, "english_or_codemixed_pct": 0.02, "numeric_token_pct": 0.03,
    "category_counts": {"disease": 3, "price": 2},
    "source_counts": {"KVK": 4, "ICAR": 3},
    "script_share": {"devanagari": 0.91, "latin": 0.06, "numeric": 0.03},
    "top_terms": [{"item": "गेहूं", "count": 18}]
  },
  "embeddings": null, "lm": null, "ner": null, "intent": null, "retrieval": null,
  "datasets": [
    {"key": "corpus_docs", "label_hi": "कॉर्पस दस्तावेज़", "label_en": "Corpus documents",
     "num_examples": 10}
  ],
  "metrics": [{
    "task": "corpus", "name_hi": "शब्दावली", "name_en": "Vocabulary", "value": 283,
    "baseline": null, "unit": "count", "higher_is_better": true,
    "note_hi": "कॉर्पस में भिन्न शब्द-प्रकार।", "note_en": "Distinct word types in the corpus."
  }],
  "confusion": {"labels": [], "matrix": []},
  "error_examples": [],
  "findings": [{
    "id": "coverage", "tone": "warning",
    "title_hi": "1/6 मॉड्यूल मापे गए; 5 अनुपलब्ध",
    "title_en": "1/6 modules measured; 5 missing",
    "body_hi": "अनुपलब्ध: ...", "body_en": "Missing: ..."
  }],
  "limitations": [{
    "key": "wrong-advice", "category": "wrong_advice", "severity": "high",
    "title_hi": "गलत सलाह का जोखिम", "title_en": "Wrong-advice risk",
    "body_hi": "...", "body_en": "..."
  }],
  "summary_hi": "...", "summary_en": "..."
}
```

`modules[].status` is `ok | partial | missing | error`. `partial` means the artifact loaded but a sub-model or
method failed (for example the NER/intent transformer error, a retrieval method error, or embedding vectors that
could not be probed). `missing` means the artifact was not found, including an unreadable file; `error` is reserved
in the contract for a section that exists but cannot be used.
`module_errors` maps the module key to `CODE: message`; `available_modules` counts every status except `missing`.
A module's `source` is repository-relative and is `null` when missing.

The six optional blocks carry the per-module detail:

- `corpus`: document/sentence/token/vocabulary counts, TTR, hapax, average lengths, English/numeric shares,
  category/source counts, script share and the top terms.
- `embeddings`: saved-model vocabulary/dim, sanity `checks` (`pass | warn | fail | skip`), six probe words per
  model with top-5 neighbours, and `probe_hit_rate` (same-category neighbours; random ≈ 0.25).
- `lm`: train/val/test split, vocabulary, test OOV rate, per-model train/val/test perplexity, best model and
  best epoch.
- `ner`: dataset/label counts, per-model micro P/R/F1, macro-F1 and token accuracy, best model/F1.
- `intent`: dataset/label/style counts, per-model accuracy, macro-F1, per-class scores, confusion matrix,
  accuracy by script style and cross-validation mean/std, best model/accuracy.
- `retrieval`: knowledge-base and evaluation counts, encoder/reranker/index names, per-method Recall@1/3/5,
  MRR, latency (`mean_ms`, `p50_ms`, `p95_ms`), per-question-type rows, `method_errors` and the best method/MRR.

`task` in `metrics` is `corpus | embeddings | lm | ner | intent | retrieval`; `unit` is `count`, `ratio`, `ppl`
or empty, and `higher_is_better` is `false` for perplexity. The top-level `confusion` is the best intent model's
matrix (or empty labels/matrix when intent is unavailable). `findings` are auto-written in Hindi and English
(`id` = `coverage | corpus-scale | embedding-sanity | lm-perplexity | ner-f1 | intent-accuracy |
retrieval-quality`, `tone` = `positive | neutral | warning | critical`). `limitations` always covers wrong-advice
risk, data bias/leakage, small data, measurement caveats, coverage/freshness and voice/privacy, with a
`category` and `severity`.

**In mock mode the metrics are illustrative sample values, not measurements of a trained model.**
