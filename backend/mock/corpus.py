from app.errors import ResourceNotFound
from app.nlp.hindi_text import HINDI_STOPWORDS, normalize
from app.schemas.corpus import (
    CorpusStatsRequest,
    CorpusStatsResponse,
    CoveragePoint,
    FreqItem,
    HistBin,
    LengthBin,
    LengthSummary,
    ScriptShare,
    WordFrequencyItem,
    ZipfPoint,
)

_DOCS, _SENTS, _TOKENS, _VOCAB, _HAPAX = 1248, 17960, 312480, 14562, 7903
_CATEGORY_COUNTS = {"disease": 412, "scheme": 236, "price": 198, "weather": 164, "general": 238}
_SOURCE_COUNTS = {"KVK": 521, "ICAR": 389, "कृषि मंत्रालय/PIB": 176, "Agmarknet": 162}

_TOP_TOKENS = [(normalize(t), c) for t, c in [
    ("के", 14820), ("में", 11230), ("की", 9870), ("है", 9540), ("का", 8120), ("और", 7650),
    ("से", 6210), ("को", 5430), ("फसल", 4120), ("पर", 3980), ("किसान", 2870), ("रोग", 2410),
    ("छिड़काव", 1860), ("प्रति", 1740), ("हेक्टेयर", 1620), ("लीटर", 1310), ("पानी", 1280),
    ("पत्तियों", 1195), ("खेत", 1150), ("बीज", 1040), ("मि.ली.", 905), ("कि.ग्रा.", 870),
]]
_NGRAMS = {
    2: [("प्रति हेक्टेयर", 1480), ("पत्तियों पर", 1215), ("मि.ली. प्रति", 1102), ("कि.ग्रा. प्रति", 964),
        ("फसल की", 903), ("रोग का", 822), ("छिड़काव करें", 781), ("लीटर पानी", 760), ("खेत में", 712),
        ("बीज उपचार", 655), ("समय पर", 610), ("किसान भाई", 586)],
    3: [("प्रति लीटर पानी", 742), ("मि.ली. प्रति लीटर", 688), ("लीटर पानी में", 655),
        ("कि.ग्रा. प्रति हेक्टेयर", 611), ("पत्तियों पर धब्बे", 402), ("रोग का प्रकोप", 330),
        ("बीज उपचार करें", 301), ("किसान क्रेडिट कार्ड", 244), ("पीएम-किसान सम्मान निधि", 231)],
}
_NGRAMS = {n: [(normalize(g), c) for g, c in items] for n, items in _NGRAMS.items()}
_HIST = [(0, 100, 140), (100, 200, 310), (200, 300, 365), (300, 400, 241), (400, 500, 118), (500, 600, 74)]
_ZIPF_RANKS = [1, 2, 3, 4, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987, 1597, 2584, 4181, 6765, 10946]
_CODE_MIXED = [
    "NPK 19:19:19 का 5 ग्राम प्रति लीटर घोल बनाएं",
    "PM-KISAN की अगली किस्त के लिए e-KYC जरूर कराएं",
    "ड्रोन से spray करने पर सब्सिडी मिलती है",
    "mandi में wheat का भाव आज स्थिर रहा",
]

_WORD_POOL = [
    "मौसम", "मिट्टी", "उर्वरक", "कीट", "सिंचाई", "बुवाई", "कटाई", "उपज", "भाव", "मंडी",
    "योजना", "बीमा", "किस्त", "सब्सिडी", "प्रशिक्षण", "सलाह", "दवा", "घोल", "स्प्रे", "खुराक",
    "गेहूं", "धान", "सरसों", "चना", "मक्का", "आलू", "टमाटर", "प्याज", "गन्ना", "बाजरा",
    "रतुआ", "ब्लाइट", "फफूंद", "वायरस", "कीटनाशक", "खरपतवार", "जलवायु", "तापमान", "बारिश", "ओला",
]
_SENTENCE_SHARES = (0.12, 0.22, 0.20, 0.15, 0.15, 0.09, 0.04, 0.03)
_WORD_SHARES = (0.18, 0.31, 0.24, 0.14, 0.08, 0.05)
_COVERAGE = ((0.10, 12), (0.25, 190), (0.50, 1750), (0.90, 9200), (0.95, 11800))
_UNITS = [("हेक्टेयर", 1620), ("लीटर", 1310), ("मि.ली.", 905), ("कि.ग्रा.", 870),
          ("ग्राम", 540), ("एकड़", 320), ("क्विंटल", 280), ("टन", 190)]
_CHEMICALS = [("प्रोपिकोनाज़ोल", 420), ("मैंकोज़ेब", 310), ("यूरिया", 290), ("डीएपी", 250),
              ("इमिडाक्लोप्रिड", 210), ("कार्बेंडाजिम", 180), ("क्लोरपाइरीफॉस", 150)]


def _word_frequency(ratio: float, vocab: int) -> list[WordFrequencyItem]:
    top = 14820 * ratio
    items: list[WordFrequencyItem] = []
    for rank in range(1, 301):
        if rank <= len(_TOP_TOKENS):
            word = _TOP_TOKENS[rank - 1][0]
        else:
            word = _WORD_POOL[(rank - len(_TOP_TOKENS) - 1) % len(_WORD_POOL)]
        items.append(WordFrequencyItem(rank=rank, item=word, count=max(1, round(top / rank ** 1.02))))
    if vocab > 300:
        items.append(WordFrequencyItem(rank=vocab, item="विरल-शब्द", count=1))
    return items


def stats(req: CorpusStatsRequest) -> CorpusStatsResponse:
    total = sum(_CATEGORY_COUNTS.values())
    r_cat = _CATEGORY_COUNTS[req.category] / total if req.category else 1.0
    r_src = 1.0
    if req.source:
        if req.source not in _SOURCE_COUNTS:
            raise ResourceNotFound(
                f"Unknown source '{req.source}'. Available: {', '.join(_SOURCE_COUNTS)}", code="CORPUS_SOURCE_UNKNOWN"
            )
        r_src = _SOURCE_COUNTS[req.source] / total
    ratio = r_cat * r_src

    docs = max(1, round(_DOCS * ratio))
    tokens = max(1, round(_TOKENS * ratio))
    sents = max(1, round(_SENTS * ratio))
    vocab = max(1, round(_VOCAB * ratio ** 0.75))
    hapax = max(0, round(_HAPAX * ratio ** 0.8))

    def scaled(value: int) -> int:
        return max(1, round(value * ratio))

    token_items = [
        (t, c) for t, c in _TOP_TOKENS
        if not (req.remove_stopwords and t in HINDI_STOPWORDS)
    ][: req.top_n]
    ngram_items = [
        (g, c) for g, c in _NGRAMS[req.ngram]
        if not (req.remove_stopwords and any(w in HINDI_STOPWORDS for w in g.split()))
    ][: req.top_n]

    top_freq = 14820 * ratio
    zipf = [
        ZipfPoint(rank=r, freq=max(1, round(top_freq / r ** 1.02)))
        for r in _ZIPF_RANKS if r < vocab
    ] + [ZipfPoint(rank=vocab, freq=1)]

    sentence_bins = [
        LengthBin(
            lower=lower,
            upper=upper,
            count=round(sents * share),
            share=share,
        )
        for (lower, upper), share in zip(
            ((1, 5), (6, 10), (11, 15), (16, 20), (21, 30), (31, 40), (41, 50), (51, None)),
            _SENTENCE_SHARES,
        )
    ]
    word_bins = [
        LengthBin(
            lower=lower,
            upper=upper,
            count=round(tokens * share),
            share=share,
        )
        for (lower, upper), share in zip(
            ((1, 2), (3, 4), (5, 6), (7, 8), (9, 10), (11, None)),
            _WORD_SHARES,
        )
    ]

    return CorpusStatsResponse(
        schema_version=1,
        num_docs=docs, num_sentences=sents, num_tokens=tokens, vocab_size=vocab, hapax_count=hapax,
        type_token_ratio=round(vocab / tokens, 4),
        avg_doc_len_tokens=round(tokens / docs, 1),
        avg_sentence_len_tokens=round(tokens / sents, 1),
        category_counts={k: round(v * r_src) for k, v in _CATEGORY_COUNTS.items()
                         if not req.category or k == req.category},
        source_counts={k: round(v * r_cat) for k, v in _SOURCE_COUNTS.items()
                       if not req.source or k == req.source},
        top_tokens=[FreqItem(item=t, count=scaled(c)) for t, c in token_items],
        ngram=req.ngram,
        top_ngrams=[FreqItem(item=g, count=scaled(c)) for g, c in ngram_items],
        zipf=zipf,
        word_frequency=_word_frequency(ratio, vocab),
        coverage_curve=[
            CoveragePoint(
                target=target,
                types=max(1, round(types * ratio ** 0.75)),
                tokens=round(tokens * target),
                share=target,
            )
            for target, types in _COVERAGE
        ],
        doc_length_histogram=[HistBin(lower=lo, upper=hi, count=round(c * ratio)) for lo, hi, c in _HIST],
        sentence_length_distribution=sentence_bins,
        sentence_length_summary=LengthSummary(mean=17.4, median=15.0, p90=31, min=1, max=96),
        word_length_distribution=word_bins,
        word_length_summary=LengthSummary(mean=4.6, median=4.0, p90=8, min=1, max=22),
        script_share=ScriptShare(devanagari=0.912, latin=0.034, numeric=0.054),
        token_script_share=ScriptShare(devanagari=0.902, latin=0.043, numeric=0.055),
        english_or_codemixed_pct=0.071,
        numeric_token_pct=0.083,
        top_units=[FreqItem(item=item, count=scaled(count)) for item, count in _UNITS],
        top_chemicals=[FreqItem(item=item, count=scaled(count)) for item, count in _CHEMICALS],
        code_mixed_examples=_CODE_MIXED,
        generated_at="2026-12-03T09:30:00+00:00",
        mock=True,
    )
