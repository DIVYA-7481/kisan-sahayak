# Kisan Sahayak API contract (v0.1)

Base URL: `http://127.0.0.1:8000/api/v1` (the Vite dev server proxies `/api` to it).
All endpoints are `POST` with `Content-Type: application/json` and UTF-8 Hindi, except `GET /health`.
Interactive docs: `http://127.0.0.1:8000/docs`.
Example arrays are shortened; field names and types are exact. Numbers in examples are illustrative.

## Conventions

- Every response has `"mock": true|false`. It is `true` when served from `backend/mock/`.
- `intent` is one of `disease | price | scheme | weather | general`.
- Entity labels: `CROP | DISEASE | SYMPTOM | PLANT_PART | PESTICIDE | FERTILIZER | LOCATION`.
  `DISEASE` also covers pests (for example माहू) for now. See the open decision in PROJECT_STATE.md.
- Input text is normalized by `app/nlp/hindi_text.normalize` (NFC, zero-width removal, Devanagari digits to ASCII,
  `|` to `।`). Responses that return offsets (`/ner/predict`) return the normalized `text`, and offsets refer to it.
- Errors:
  - `422` validation: `{"detail":[{"loc":["body","text"],"msg":"...","type":"..."}]}`
  - `404` unknown resource (e.g. crop): `{"detail":"Crop 'xyz' is not in the mock price table. Available: ..."}`
  - `501` real module not built and mock off:
    `{"detail":{"code":"NOT_IMPLEMENTED","module":"ner","message":"..."}}`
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

## POST /lm/perplexity

Request
```json
{"text": "गेहूं की फसल में पीला रतुआ रोग लगा है।", "models": ["trigram", "muril"]}
```
`models` (1-5 of `unigram | bigram | trigram | muril | indicbert`, default `["trigram"]`).

Response
```json
{
  "text": "गेहूं की फसल में पीला रतुआ रोग लगा है।",
  "results": [
    {"model": "trigram", "metric": "perplexity", "perplexity": 181.4, "avg_log_prob": -5.2,
     "num_tokens": 9,
     "token_scores": [{"token": "गेहूं", "log_prob": -6.1}, {"token": "की", "log_prob": -1.9}]},
    {"model": "muril", "metric": "pseudo_perplexity", "perplexity": 13.5, "avg_log_prob": -2.6,
     "num_tokens": 9, "token_scores": [{"token": "गेहूं", "log_prob": -3.3}]}
  ],
  "mock": true
}
```
`metric` is `pseudo_perplexity` for masked LMs (MuRIL, IndicBERT). It is not directly comparable with n-gram perplexity.
`log_prob` is the natural log.

## POST /ner/predict

Request
```json
{"text": "पंजाब में गेहूं की पत्तियों पर पीला रतुआ दिख रहा है", "model": "crf"}
```
`model`: `crf | muril` (default crf).

Response
```json
{
  "text": "पंजाब में गेहूं की पत्तियों पर पीला रतुआ दिख रहा है",
  "model": "crf",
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

## POST /intent/predict

Request
```json
{"text": "आज गेहूं का मंडी भाव क्या है", "model": "tfidf_lr"}
```
`model`: `tfidf_lr | muril` (default tfidf_lr).

Response
```json
{
  "text": "आज गेहूं का मंडी भाव क्या है", "model": "tfidf_lr",
  "intent": "price", "confidence": 0.8913,
  "scores": {"disease": 0.0279, "price": 0.8913, "scheme": 0.0279, "weather": 0.0279, "general": 0.025},
  "matched_keywords": ["भाव", "मंडी"],
  "mock": true
}
```

## POST /retrieval/search

Request
```json
{"query": "गेहूं की पत्तियों पर पीली धारियां", "method": "tfidf", "top_k": 3, "category": null}
```
`method`: `tfidf | embedding | transformer` (default tfidf). `top_k` 1-20 (default 5). `category`: intent label or null.

Response
```json
{
  "query": "गेहूं की पत्तियों पर पीली धारियां",
  "normalized_query": "गेहूं की पत्तियों पर पीली धारियां",
  "method": "tfidf",
  "results": [
    {"doc_id": "D001", "rank": 1, "score": 0.8123, "category": "disease",
     "title": "गेहूं में पीला रतुआ रोग: पहचान और प्रबंधन",
     "snippet": "गेहूं की फसल में पीला रतुआ रोग होने पर पत्तियों पर पीली धारियां दिखाई देती हैं...",
     "source": {"name": "ICAR-IIWBR (नमूना)", "title": "गेहूं में पीला रतुआ रोग: पहचान और प्रबंधन",
                "url": "https://iiwbr.icar.gov.in/", "doc_id": "D001"}}
  ],
  "latency_ms": 3.1,
  "mock": true
}
```
In mock mode `latency_ms` is a fixed simulated figure per method.

## POST /chat

Request
```json
{
  "message": "गेहूं की पत्तियों पर पीली धारियां दिख रही हैं, क्या करें?",
  "session_id": null,
  "history": [{"role": "user", "content": "नमस्ते"}, {"role": "assistant", "content": "नमस्ते! मैं किसान सहायक हूं।"}]
}
```
`history` has at most 20 turns; `role` is `user | assistant`. `session_id` is null on the first turn.

Response
```json
{
  "session_id": "a1b2c3d4e5f6",
  "reply": "गेहूं के बारे में आपकी समस्या के लिए यह जानकारी उपयोगी है:\n\nगेहूं की फसल में पीला रतुआ रोग होने पर ...",
  "intent": "disease", "intent_confidence": 0.93,
  "entities": [{"text": "गेहूं", "label": "CROP", "start": 0, "end": 5, "score": 0.93}],
  "sources": [{"name": "ICAR-IIWBR (नमूना)", "title": "गेहूं में पीला रतुआ रोग: पहचान और प्रबंधन",
               "url": "https://iiwbr.icar.gov.in/", "doc_id": "D001"}],
  "retrieved": [{"doc_id": "D001", "rank": 1, "score": 0.91, "category": "disease", "title": "...", "snippet": "...",
                 "source": {"name": "ICAR-IIWBR (नमूना)", "title": "...", "url": "https://iiwbr.icar.gov.in/", "doc_id": "D001"}}],
  "follow_ups": ["गेहूं में यह रोग दोबारा न हो, इसके लिए क्या करें?", "जैविक विकल्प से इसका नियंत्रण कैसे करें?"],
  "disclaimer": "यह सलाह केवल सामान्य जानकारी के लिए है ...",
  "trace": [{"step": "normalize", "summary": "NFC, zero-width removed", "latency_ms": 0.4},
            {"step": "intent", "summary": "disease (0.93)", "latency_ms": 1.2}],
  "mock": true
}
```
Price and scheme intents are answered from the mandi and scheme modules. `retrieved` is then empty.

## POST /mandi/price

Request
```json
{"crop": "गेहूं", "market": null, "state": null, "days": 7}
```
`crop` accepts a Hindi or English name (wheat, tomato, ...). `days` 1-90 (default 7).

Response
```json
{
  "crop": "wheat", "crop_hi": "गेहूं", "market": "आज़ादपुर मंडी", "state": "दिल्ली", "unit": "₹/क्विंटल",
  "latest": {"date": "2026-12-03", "min_price": 2315, "max_price": 2630, "modal_price": 2458},
  "series": [{"date": "2026-11-27", "min_price": 2300, "max_price": 2610, "modal_price": 2441},
             {"date": "2026-12-03", "min_price": 2315, "max_price": 2630, "modal_price": 2458}],
  "trend": "stable", "change_pct": 0.7,
  "advisory_hi": "भाव लगभग स्थिर हैं। बिक्री से पहले अपनी नजदीकी मंडी में भाव की पुष्टि कर लें।",
  "source": {"name": "Agmarknet (नमूना डेटा)", "url": "https://agmarknet.gov.in/"},
  "mock": true
}
```
`trend` is `up | down | stable` (change over the window greater than +1.5%, below -1.5%, otherwise stable).
Unknown crop returns 404.

## POST /schemes/search

Request
```json
{"query": "फसल बीमा", "category": null, "top_k": 3}
```
`category`: `income_support | insurance | credit | energy | soil | irrigation` or null. `top_k` 1-10 (default 3).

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
    "url": "https://pmfby.gov.in/", "score": 0.85
  }],
  "mock": true
}
```

## POST /summarize

Request
```json
{"text": "गेहूं की फसल में पीला रतुआ रोग होने पर पत्तियों पर पीली धारियां दिखाई देती हैं। ...", "max_sentences": 2, "method": "extractive"}
```
`max_sentences` 1-10 (default 3). `method`: `extractive | abstractive` (default extractive). `text` up to 20000 characters.

Response
```json
{
  "summary": "गेहूं की फसल में पीला रतुआ रोग होने पर पत्तियों पर पीली धारियां दिखाई देती हैं। ...",
  "method": "extractive",
  "sentences": [{"index": 0, "text": "गेहूं की फसल में ...।", "score": 1.0, "selected": true},
                {"index": 1, "text": "ठंडा और नम मौसम ...।", "score": 0.41, "selected": false}],
  "num_sentences_in": 5, "num_sentences_out": 2, "compression_ratio": 0.38,
  "note": null, "mock": true
}
```
In mock mode `abstractive` returns the extractive result and sets `note`.

## POST /evaluation/summary

Request
```json
{"include_examples": true}
```

Response
```json
{
  "generated_at": "2026-12-03T09:30:00+00:00",
  "datasets": [{"key": "corpus", "label_hi": "कॉर्पस दस्तावेज़", "label_en": "Corpus documents",
                "num_examples": 1248}],
  "metrics": [{
    "task": "intent", "name_hi": "सटीकता", "name_en": "Accuracy",
    "value": 0.914, "baseline": 0.842, "unit": "", "higher_is_better": true,
    "note_hi": "TF-IDF + Logistic Regression बनाम कीवर्ड बेसलाइन।",
    "note_en": "TF-IDF + Logistic Regression vs keyword baseline."
  }],
  "confusion": {
    "labels": ["disease", "price", "scheme", "weather", "general"],
    "matrix": [[188, 2, 3, 4, 3], [1, 176, 5, 2, 4], [2, 4, 171, 1, 6],
               [5, 1, 2, 182, 4], [4, 3, 5, 3, 178]]
  },
  "error_examples": [{
    "task": "intent", "input": "गेहूं का भाव बताइए और बीमा की जानकारी भी दीजिए",
    "expected": "price", "predicted": "scheme",
    "note_hi": "एक ही प्रश्न में दो इरादे हैं; अभी क्लासिफायर एक लेबल चुनता है।",
    "note_en": "The query contains two intents; the classifier currently returns one label."
  }],
  "summary_hi": "नमूना रिपोर्ट: ...", "summary_en": "Sample report: ...",
  "mock": true
}
```

`task` is one of `intent | ner | retrieval | lm | summarize`. `unit` is `""` or `"ppl"`.
**The mock metrics are illustrative sample values, not measurements of a trained model.**
Set `include_examples` to `false` to omit `error_examples`.
