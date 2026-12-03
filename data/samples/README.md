# Sample Hindi corpus

This directory contains a tiny, illustrative Hindi agricultural corpus used to
exercise the Module 3 pipeline. It is **not** a scraped production corpus and
must not be treated as agronomic advice.

The files intentionally cover:

- plain text, HTML and KCC-style CSV input;
- all five document categories (`disease`, `price`, `scheme`, `weather`, `general`);
- multiple sources (`KVK`, `ICAR`, `Agmarknet`, `कृषि मंत्रालय/PIB`, `Wikipedia`);
- danda/question/exclamation sentence endings, abbreviations (`मि.ली.`, `कि.ग्रा.`,
  `ग्रा.`, `प्रति हे.`), decimals (`2.5`), units, chemical names and code-mixed
  tokens (`NPK`, `PM-KISAN`, `e-KYC`);
- HTML navigation/header/footer boilerplate and English-only lines that the
  cleaner should tag, count and remove.

Run the pipeline from the repository root:

```bash
python -m scripts.corpus build
```

The generated artifacts live in `data/raw/ingested.jsonl` and
`data/cleaned/{docs.jsonl,stats.json,english_fragments.jsonl}`. Those directories
are git-ignored; this sample directory is tracked.

For real collection guidance and source links, see
[`scripts/corpus/README.md`](../../scripts/corpus/README.md).
