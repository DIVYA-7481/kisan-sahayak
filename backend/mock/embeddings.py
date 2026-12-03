import hashlib

from fastapi import HTTPException

from app.nlp.hindi_text import normalize
from app.nlp.lexicons import word_category
from app.schemas.embeddings import (
    AnalogyRequest,
    AnalogyResponse,
    CompareModelResult,
    CompareRequest,
    CompareResponse,
    EmbeddingCorpusInfo,
    Neighbor,
    NeighborsRequest,
    NeighborsResponse,
    ProjectPoint,
    ProjectRequest,
    ProjectResponse,
)

_RAW = {
    "गेहूं": [("धान", .78), ("जौ", .76), ("सरसों", .74), ("चना", .71), ("रबी", .69),
              ("बुवाई", .66), ("मक्का", .64), ("उपज", .61), ("किस्म", .58), ("खाद", .56)],
    "धान": [("रोपाई", .80), ("खरीफ", .77), ("बासमती", .74), ("पराली", .70), ("सिंचाई", .66),
            ("ब्लास्ट", .64), ("गेहूं", .62), ("नर्सरी", .60), ("उपज", .57), ("कीट", .55)],
    "रतुआ": [("झुलसा", .77), ("कंडुआ", .73), ("फफूंद", .72), ("फफूंदनाशी", .70), ("पत्तियों", .66),
             ("प्रकोप", .65), ("रोग", .63), ("ब्लास्ट", .61), ("प्रोपिकोनाज़ोल", .59), ("छिड़काव", .57)],
    "यूरिया": [("डीएपी", .84), ("नाइट्रोजन", .80), ("उर्वरक", .79), ("खाद", .77), ("पोटाश", .74),
               ("एनपीके", .71), ("फास्फोरस", .68), ("टॉपड्रेसिंग", .64), ("जिंक", .61), ("गोबर", .55)],
    "कीटनाशक": [("दवा", .80), ("छिड़काव", .78), ("इमिडाक्लोप्रिड", .74), ("फफूंदनाशी", .72), ("कीट", .70),
                ("नीम", .64), ("खरपतवारनाशी", .63), ("जैविक", .60), ("मात्रा", .58), ("सुरक्षा", .55)],
    "टमाटर": [("आलू", .80), ("बैंगन", .78), ("मिर्च", .75), ("प्याज", .69), ("झुलसा", .66),
              ("सब्जी", .65), ("नर्सरी", .61), ("पौध", .59), ("फल", .56), ("मंडी", .52)],
    "सब्सिडी": [("अनुदान", .82), ("योजना", .76), ("किसानों", .70), ("ऋण", .68), ("बीमा", .66),
                ("पंजीकरण", .62), ("किस्त", .60), ("पात्रता", .58), ("बैंक", .55), ("आवेदन", .53)],
}
# Keep the display form of each neighbour so spelling variants (गेहूँ) stay distinct
# from the normalised query (गेहूं). The lookup helper returns normalised forms for
# retrieval, while the explorer shows the human-readable spelling.
_TABLE = {
    normalize(k): [(w, normalize(w), s) for w, s in v]
    for k, v in _RAW.items()
}
_ALIASES = {normalize("गेहूँ"): normalize("गेहूं"), normalize("चावल"): normalize("धान")}
_VOCAB = sorted(set(_RAW) | {w for v in _RAW.values() for w, _ in v})
_VOCAB_KEYS = {normalize(word) for word in _VOCAB}

MOCK_CORPUS = EmbeddingCorpusInfo(
    num_docs=10,
    num_sentences=61,
    num_tokens=689,
    vocab_size=len(_VOCAB),
    small_corpus=False,
    warning=(
        "Mock mode uses a small hand-written sample vocabulary. "
        "Set USE_MOCK_EMBEDDINGS=false after training to explore the real vectors."
    ),
)

_CATEGORY_CENTERS = {
    "crop": (-1.4, 0.9),
    "disease": (1.2, 1.2),
    "pesticide": (1.4, -1.0),
    "other": (0.0, -1.4),
}


def _grams(word: str) -> set[str]:
    return {word[i:i + 3] for i in range(max(1, len(word) - 2))}


def lookup(word: str) -> list[tuple[str, float]]:
    """Normalised neighbor table for an in-vocabulary word (used by retrieval query expansion)."""
    key = normalize(word)
    return [(nw, s) for _, nw, s in _TABLE.get(_ALIASES.get(key, key), [])]


def _items(req: NeighborsRequest) -> list[Neighbor]:
    word = normalize(req.word)
    base = _TABLE.get(_ALIASES.get(word, word))
    if base:
        scale = 1.0 if req.model == "word2vec" else 1.03
        typed = req.word.strip()
        return [
            Neighbor(
                word=display,
                score=round(min(0.99, score * scale), 4),
                category=word_category(display),
            )
            for display, key, score in base
            if key != word and display != typed
        ][: req.top_k]

    if req.model == "word2vec":
        return []

    grams = _grams(word)
    scored = sorted(
        ((len(grams & _grams(candidate)) / len(grams | _grams(candidate)), candidate)
         for candidate in _VOCAB if normalize(candidate) != word),
        reverse=True,
    )
    top = [(score, candidate) for score, candidate in scored if score > 0] or scored
    return [
        Neighbor(
            word=candidate,
            score=round(0.40 + 0.5 * score, 4),
            category=word_category(candidate),
        )
        for score, candidate in top[: req.top_k]
    ]


def neighbors(req: NeighborsRequest) -> NeighborsResponse:
    word = normalize(req.word)
    base = _TABLE.get(_ALIASES.get(word, word))
    items = _items(req)
    return NeighborsResponse(
        word=word,
        model=req.model,
        in_vocab=base is not None,
        subword_fallback=base is None and req.model == "fasttext",
        neighbors=items,
        corpus=MOCK_CORPUS,
        mock=True,
    )


def _analogy_candidates(positive: list[str], negative: list[str], top_k: int) -> list[Neighbor]:
    seen = set(positive + negative)
    target = word_category(positive[0]) if positive else "other"
    rows: list[tuple[bool, float, str]] = []
    for word in positive:
        for display, key, score in _TABLE.get(_ALIASES.get(word, word), []):
            if key in seen:
                continue
            seen.add(key)
            rows.append((word_category(key) == target, score, display))

    # Small corpora often do not contain enough related words; fill from the
    # sample vocabulary so the demo still renders a complete table.
    if len(rows) < top_k:
        for candidate in _VOCAB:
            key = normalize(candidate)
            if key in seen:
                continue
            seen.add(key)
            rows.append((word_category(key) == target, 0.45, candidate))

    rows.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [
        Neighbor(word=word, score=round(score, 4), category=word_category(word))
        for _, score, word in rows[:top_k]
    ]


def analogy(req: AnalogyRequest) -> AnalogyResponse:
    positive = [normalize(word) for word in req.positive]
    negative = [normalize(word) for word in req.negative if word.strip()]
    in_vocab = all(
        word in _VOCAB_KEYS or word in _ALIASES
        for word in positive + negative
    )
    note = None
    results: list[Neighbor] = []
    if len(positive) + len(negative) < 3:
        note = "An analogy needs at least three words (for example गेहूं + धान - सिंचाई)."
    else:
        results = _analogy_candidates(positive, negative, req.top_k)
        if not results:
            note = "No analogy result was found in the sample vocabulary."
    return AnalogyResponse(
        positive=positive,
        negative=negative,
        model=req.model,
        in_vocab=in_vocab,
        subword_fallback=req.model == "fasttext" and not in_vocab,
        results=results,
        note=note,
        corpus=MOCK_CORPUS,
        mock=True,
    )


def _jitter(word: str, spread: float = 0.55) -> tuple[float, float]:
    digest = hashlib.sha256(word.encode("utf-8")).digest()
    x = (digest[0] / 255.0 - 0.5) * 2.0 * spread
    y = (digest[1] / 255.0 - 0.5) * 2.0 * spread
    return x, y


def project(req: ProjectRequest) -> ProjectResponse:
    words = [normalize(word) for word in req.words] if req.words else list(_VOCAB[: req.top_n])
    points: list[ProjectPoint] = []
    skipped: list[str] = []
    for word in words:
        in_vocab = word in _VOCAB_KEYS
        if not in_vocab and req.model == "word2vec":
            skipped.append(word)
            continue
        category = word_category(word)
        cx, cy = _CATEGORY_CENTERS[category]
        dx, dy = _jitter(word)
        points.append(
            ProjectPoint(
                word=word,
                x=round(cx + dx, 4),
                y=round(cy + dy, 4),
                category=category,
                in_vocab=in_vocab,
            )
        )

    minimum = 5 if req.method == "tsne" else 3
    if len(points) < minimum:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "EMBEDDINGS_PROJECTION_TOO_SMALL",
                "message": (
                    f"Need at least {minimum} usable words for {req.method.upper()}, "
                    f"but only {len(points)} were found."
                ),
                "available": len(points),
            },
        )

    counts: dict[str, int] = {}
    for point in points:
        counts[point.category] = counts.get(point.category, 0) + 1
    note = None
    if skipped:
        note = f"Skipped {len(skipped)} word(s) with no vector in {req.model}."
    return ProjectResponse(
        model=req.model,
        method=req.method,
        points=points,
        explained_variance=[0.41, 0.23] if req.method == "pca" else [],
        categories=counts,
        skipped_words=skipped,
        note=note,
        corpus=MOCK_CORPUS,
        mock=True,
    )


def compare(req: CompareRequest) -> CompareResponse:
    models: list[CompareModelResult] = []
    for name in ("fasttext", "word2vec"):
        result = neighbors(NeighborsRequest(word=req.word, model=name, top_k=req.top_k))
        models.append(
            CompareModelResult(
                model=name,
                in_vocab=result.in_vocab,
                subword_fallback=result.subword_fallback,
                neighbors=result.neighbors,
            )
        )

    fasttext_words = {item.word for item in models[0].neighbors}
    word2vec_words = {item.word for item in models[1].neighbors}
    overlap = [item.word for item in models[0].neighbors if item.word in word2vec_words]
    union = fasttext_words | word2vec_words
    note = None
    if not models[1].in_vocab:
        note = (
            "Word2Vec has no vector for this word in the sample vocabulary; "
            "FastText used character n-grams to propose neighbours."
        )
    return CompareResponse(
        word=normalize(req.word),
        models=models,
        overlap=overlap,
        overlap_pct=round(len(overlap) / len(union), 4) if union else 0.0,
        same_top=bool(
            models[0].neighbors
            and models[1].neighbors
            and models[0].neighbors[0].word == models[1].neighbors[0].word
        ),
        note=note,
        corpus=MOCK_CORPUS,
        mock=True,
    )
