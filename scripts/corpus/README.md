# Hindi corpus pipeline (Module 3)

This package collects Hindi agricultural text, repairs encodings, removes web/PDF
boilerplate, segments sentences and tokens with the shared runtime rules, and
writes the corpus snapshot consumed by `POST /api/v1/corpus/stats`. The API's
`POST /api/v1/corpus/analyze` reuses the same aggregation code for uploaded files.

It is standard-library only. PDF ingestion additionally needs the `pdftotext`
binary from Poppler.

## Quick start

From the repository root:

```bash
python -m scripts.corpus build
```

Windows with the project virtual environment:

```powershell
backend\.venv\Scripts\python.exe -m scripts.corpus build
```

The default input is the tracked sample corpus in `data/samples/`. Outputs:

| Artifact | Purpose |
| --- | --- |
| `data/raw/ingested.jsonl` | one raw record per source document/CSV row |
| `data/cleaned/docs.jsonl` | cleaned documents with category/source metadata |
| `data/cleaned/stats.json` | full corpus statistics + per-document token records |
| `data/cleaned/english_fragments.jsonl` | audit of tagged/removed English fragments |

`data/raw/*` and `data/cleaned/*` are git-ignored; the sample corpus is tracked.

## Commands

```bash
# Full pipeline: ingest -> clean -> stats
python -m scripts.corpus build

# Use a real collection directory and override metadata
python -m scripts.corpus build --input data/raw/kvk --source KVK --category disease

# Individual stages
python -m scripts.corpus ingest --input data/raw --out data/raw/ingested.jsonl
python -m scripts.corpus clean --input data/raw/ingested.jsonl
python -m scripts.corpus stats --docs data/cleaned/docs.jsonl

# Encoding health report (UTF-8 validity, BOM, CRLF, NULs, Devanagari chars)
python -m scripts.corpus check data/raw/kvk/gehu.pdf.txt

# Iconv-style conversion to UTF-8 with LF endings
python -m scripts.corpus convert input.txt output.txt
python -m scripts.corpus convert input.txt output.txt --from-encoding cp1252
```

Useful flags: `--top-n`, `--ngram {2,3}`, `--keep-english`, `--source`, `--category`.

## Input layout

A directory tree is scanned recursively for `.pdf`, `.html`, `.htm`, `.txt`,
`.csv` and `.tsv`. The first path component under the input root is used as the
source name:

```text
data/raw/
  kvk/
    gehu_pila_ratua.pdf
    tamatar_jhulsa.html
  icar/
    sarson_khad.txt
  agmarknet/
    gehu_bhav.csv
  pib/
    pm_kisan.html
```

Recognized folder aliases include `kvk`, `icar`, `pib`, `agmarknet`, `wikipedia`,
`kcc`, `news`, and their Hindi equivalents. Unknown folders are kept as the
source label.

### Sidecar metadata

Override source, category, title, URL or date with `file.ext.meta.json`:

```json
{
  "source": "ICAR",
  "category": "disease",
  "title": "गेहूं में पीला रतुआ",
  "url": "https://example.org/advisory",
  "date": "2026-11-20"
}
```

A directory-level `metadata.json` keyed by filename is also supported. Valid
categories are `disease`, `price`, `scheme`, `weather`, `general`. If no category
is supplied, a weighted Hindi/English keyword classifier assigns one; unmatched
documents become `general`.

### KCC-style CSV

The CSV reader sniffs `,`, `;`, tab and `|`. It recognizes common KCC columns such
as `QueryText`/`Question`/`प्रश्न` and `AnswerText`/`Answer`/`उत्तर`, plus
`Category`, `Source`, `Date`, `Crop`, `StateName` and `District`. Each row becomes
one document. If no query/answer columns are found, all non-empty cells are
joined. Header detection is tolerant of case and punctuation.

## Hindi source list

Collect only material you are allowed to use; check each site's terms, robots.txt
and licence, and keep the source URL in the sidecar metadata.

| Source | What to collect | Entry point |
| --- | --- | --- |
| Kisan Call Centre (KCC) dataset | farmer query/answer pairs, crop, category, state | <https://data.gov.in/> (search "Kisan Call Centre") |
| ICAR | crop advisories, package of practices, pest notes | <https://icar.org.in/> |
| Krishi Vigyan Kendra (KVK) | district advisories, pamphlets, demonstration notes | <https://kvk.icar.gov.in/> |
| Agriculture universities | Hindi extension bulletins and crop pages | e.g. <https://www.gbpuat.ac.in/>, <https://www.hau.ac.in/>, <https://www.jnkvv.org/> |
| PM-KISAN and scheme pages | eligibility, instalments, e-KYC, application steps | <https://pmkisan.gov.in/>, <https://agriwelfare.gov.in/> |
| PIB agriculture releases | scheme and policy announcements in Hindi | <https://pib.gov.in/> |
| Hindi Wikipedia crop pages | crop descriptions, seasons, uses | <https://hi.wikipedia.org/> (e.g. गेहूं, धान, सरसों) |
| Agmarknet | mandi prices, commodity and state tables | <https://agmarknet.gov.in/> |
| Agri news sites | current advisories and market news | e.g. <https://www.kisantak.in/>, <https://www.krishijagran.com/> |

For PDFs, install Poppler and make sure `pdftotext` is on `PATH`:

- Windows: <https://github.com/oschwartz10612/poppler-windows/releases>
- Ubuntu/Debian: `sudo apt install poppler-utils`
- macOS: `brew install poppler`

If a PDF is present and `pdftotext` is missing, ingestion stops with an actionable
error instead of silently producing empty documents.

## Cleaning rules

1. **Encoding**: detect UTF-8 BOM/UTF-16/UTF-32, strict UTF-8, then Windows-1252/
   Latin-1; normalize CRLF/CR to LF; strip BOMs on output.
2. **HTML**: parse with `html.parser`; drop `script`, `style`, `noscript`, `nav`,
   `header`, `footer`, `aside`, `form`, `iframe`, and class/id markers such as
   `menu`, `sidebar`, `breadcrumb`, `cookie`, `share`, `banner`, `promo`.
3. **Headers/footers**: remove short lines repeated across at least two documents,
   plus page numbers (`Page 1 of 2`, `पृष्ठ 2`), bare number lines, URL/email-only
   lines and copyright lines.
4. **Unicode**: NFC normalization, zero-width characters removed, Devanagari
   digits mapped to ASCII, `|` treated as a danda, whitespace collapsed. These
   rules live in `backend/app/nlp/hindi_text.py` and are shared with the API.
5. **English fragments**: Latin runs are tagged `<EN>...</EN>` and counted
   *before* removal. English-only sentences and mostly-English boilerplate are
   dropped; short inline code-mixed terms (`PM-KISAN`, `NPK`, `e-KYC`) stay in the
   Hindi text. The audit is written to `english_fragments.jsonl`.
6. **Stray numbers**: standalone page numbers are removed; measurement numbers
   such as `2.5`, `2,450` and `19:19:19` are preserved.
7. **Sentences**: split on `।`, `॥`, `?`, `!` and on `.` followed by whitespace,
   while protecting abbreviations (`मि.ली.`, `कि.ग्रा.`, `ग्रा.`, `प्रति हे.`,
   `से.मी.`, `रु.`, …) and decimals (`2.5`).
8. **Tokens**: Devanagari-aware regex keeps matras and conjuncts intact; hyphens
   keep `PM-KISAN`/`ई-केवाईसी` together; abbreviations and decimals remain one
   token. Corpus statistics count word tokens only (punctuation/danda excluded).

## `stats.json`

Top-level fields include:

- corpus size: `num_docs`, `num_sentences`, `num_tokens`, `vocab_size`,
  `hapax_count`, `type_token_ratio`, average document/sentence length;
- `word_frequency` (full ranked list), `top_tokens`, `top_ngrams`, `ngrams` (2 and
  3), `zipf`, `coverage_curve` with `target`, `types`, `tokens` and `share` for
  10/25/50/90/95% of tokens;
- `sentence_length_distribution` and `word_length_distribution` with per-bin
  `share`, plus `sentence_length_summary`/`word_length_summary` (mean, median,
  p90, min, max) and `doc_length_histogram`;
- `script_share` (character-level), `token_script_share` (one class per word
  token), `english_or_codemixed_pct`, `numeric_token_pct`;
- `top_units`, `top_chemicals` (shared lexicons in
  `backend/app/nlp/lexicons.py`);
- `category_counts`, `source_counts`, `cleaning` counters and `metadata`;
- `documents`: compact per-document sentence token lists used by the API to apply
  category/source filters without re-reading the corpus.

`POST /api/v1/corpus/stats` reads this file at request time (cached by mtime) and
returns the `CorpusStatsResponse` contract. If the file is missing, the real mode
returns HTTP 503 with code `CORPUS_NOT_BUILT`; mock mode is unaffected.

`POST /api/v1/corpus/analyze` runs the same aggregation on an uploaded `.txt`/`.md`
file (JSON `{filename, text, top_n, ngram, remove_stopwords}`). It always uses the
real pipeline, even in mock mode, and does not write to `data/cleaned/`. The
dashboard uses it for its "Analyse a new file" widget.

## Tests

```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

`backend/tests/test_corpus_pipeline.py` covers encoding/BOM/CRLF conversion,
HTML/boilerplate cleaning, English tagging/removal, abbreviation/decimal-safe
segmentation, Devanagari tokenization, statistics, sample-corpus coverage, the
real `/corpus/stats` endpoint (including filters and the missing-file 503) and
`/corpus/analyze` (real pipeline in mock mode, empty-file and file-type errors).
