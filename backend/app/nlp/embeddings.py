"""Runtime access to the trained FastText and Word2Vec models.

Models are produced by ``python -m scripts.embeddings`` and loaded lazily from
``settings.model_dir``. The loader is cached by file mtime, so retraining while
the API is running is picked up on the next request.
"""
from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional, Sequence

from fastapi import HTTPException

from app.config import get_settings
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

_MODEL_FILES = {
    "word2vec": "word2vec.model",
    "fasttext": "fasttext.model",
}
_META_FILE = "embeddings_meta.json"


def _model_dir() -> Path:
    return get_settings().model_dir


def _http_error(status_code: int, code: str, message: str, **extra: Any) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message, **extra})


def _not_built(path: Path) -> HTTPException:
    return _http_error(
        503,
        "EMBEDDINGS_NOT_BUILT",
        "Embedding models are not available. Run "
        "`python -m scripts.embeddings` after building the corpus.",
        path=str(path),
    )


def _dependency_missing() -> HTTPException:
    return _http_error(
        503,
        "EMBEDDINGS_DEPENDENCY_MISSING",
        "The embedding runtime needs gensim, numpy and scikit-learn. "
        "Install them with `pip install -r backend/requirements-ml.txt`.",
    )


@lru_cache(maxsize=4)
def _load_bundle(
    word2vec_path: str,
    fasttext_path: str,
    meta_path: str,
    word2vec_mtime: int,
    fasttext_mtime: int,
    meta_mtime: int,
) -> dict[str, Any]:
    try:
        from gensim.models import FastText, Word2Vec
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _dependency_missing() from exc

    try:
        word2vec = Word2Vec.load(word2vec_path)
        fasttext = FastText.load(fasttext_path)
    except Exception as exc:
        raise _http_error(
            503,
            "EMBEDDINGS_INVALID",
            f"Could not load the trained embedding models: {exc}",
            path=str(Path(word2vec_path).parent),
        ) from exc

    meta: dict[str, Any] = {}
    if meta_path and Path(meta_path).exists():
        try:
            meta = json.loads(Path(meta_path).read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            meta = {}
    return {"word2vec": word2vec, "fasttext": fasttext, "meta": meta}


def _bundle() -> dict[str, Any]:
    directory = _model_dir()
    paths = {name: directory / filename for name, filename in _MODEL_FILES.items()}
    missing = [path for path in paths.values() if not path.exists()]
    if missing:
        raise _not_built(missing[0])
    meta_path = directory / _META_FILE
    try:
        mtimes = {name: path.stat().st_mtime_ns for name, path in paths.items()}
        meta_mtime = meta_path.stat().st_mtime_ns if meta_path.exists() else 0
    except OSError as exc:
        raise _http_error(
            503,
            "EMBEDDINGS_INVALID",
            f"Could not read the embedding model files: {exc}",
            path=str(directory),
        ) from exc
    return _load_bundle(
        str(paths["word2vec"]),
        str(paths["fasttext"]),
        str(meta_path),
        mtimes["word2vec"],
        mtimes["fasttext"],
        meta_mtime,
    )


def _corpus_info(bundle: dict[str, Any]) -> EmbeddingCorpusInfo:
    meta = bundle.get("meta") or {}
    corpus = meta.get("corpus") if isinstance(meta.get("corpus"), dict) else {}
    models = meta.get("models") if isinstance(meta.get("models"), dict) else {}
    vocab_size = int(
        corpus.get("vocab_size")
        or min(len(bundle["word2vec"].wv), len(bundle["fasttext"].wv))
        or 0
    )
    return EmbeddingCorpusInfo(
        num_docs=int(corpus.get("num_docs") or 0),
        num_sentences=int(corpus.get("num_sentences") or 0),
        num_tokens=int(corpus.get("num_tokens") or 0),
        vocab_size=vocab_size,
        small_corpus=bool(corpus.get("small_corpus")),
        warning=corpus.get("warning"),
    )


def _normalize(word: str) -> str:
    return normalize(word).casefold().strip()


def _vector(wv: Any, word: str, model: str) -> Optional[Any]:
    if word in wv.key_to_index:
        return wv[word]
    if model == "fasttext":
        try:
            return wv[word]
        except (KeyError, ValueError):
            return None
    return None


def _neighbors_for(
    bundle: dict[str, Any],
    model: str,
    word: str,
    top_k: int,
) -> tuple[list[Neighbor], bool, bool]:
    wv = bundle[model].wv
    in_vocab = word in wv.key_to_index
    vector = _vector(wv, word, model)
    if vector is None:
        return [], False, False

    try:
        raw = wv.most_similar(
            positive=[vector],
            topn=min(max(top_k * 2, top_k + 1), len(wv)),
        )
    except (KeyError, ValueError, RuntimeError):
        raw = []

    neighbors: list[Neighbor] = []
    for candidate, score in raw:
        if candidate == word:
            continue
        neighbors.append(
            Neighbor(
                word=candidate,
                score=round(float(score), 4),
                category=word_category(candidate),
            )
        )
        if len(neighbors) >= top_k:
            break
    return neighbors, in_vocab, model == "fasttext" and not in_vocab


def neighbors(req: NeighborsRequest) -> NeighborsResponse:
    bundle = _bundle()
    word = _normalize(req.word)
    items, in_vocab, fallback = _neighbors_for(bundle, req.model, word, req.top_k)
    return NeighborsResponse(
        word=word,
        model=req.model,
        in_vocab=in_vocab,
        subword_fallback=fallback,
        neighbors=items,
        corpus=_corpus_info(bundle),
        mock=False,
    )


def analogy(req: AnalogyRequest) -> AnalogyResponse:
    bundle = _bundle()
    positive = [_normalize(word) for word in req.positive]
    negative = [_normalize(word) for word in req.negative if word.strip()]
    wv = bundle[req.model].wv

    in_vocab = all(word in wv.key_to_index for word in positive + negative)
    subword_fallback = req.model == "fasttext" and not in_vocab
    note: Optional[str] = None
    results: list[Neighbor] = []

    missing = [word for word in positive + negative if word not in wv.key_to_index]
    if req.model == "word2vec" and missing:
        note = (
            "Word2Vec has no vector for: " + ", ".join(missing) +
            ". Choose FastText to use character n-grams for unknown words."
        )
    elif len(positive) + len(negative) < 3:
        note = "An analogy needs at least three words (for example गेहूं + धान - सिंचाई)."
    else:
        try:
            terms = [
                word if word in wv.key_to_index else wv[word]
                for word in positive + negative
            ]
            raw = wv.most_similar(
                positive=terms[: len(positive)],
                negative=terms[len(positive):],
                topn=min(max(req.top_k * 2, req.top_k + 1), len(wv)),
            )
            excluded = set(positive + negative)
            for candidate, score in raw:
                if candidate in excluded:
                    continue
                results.append(
                    Neighbor(
                        word=candidate,
                        score=round(float(score), 4),
                        category=word_category(candidate),
                    )
                )
                if len(results) >= req.top_k:
                    break
            if not results:
                note = (
                    "No analogy result was found. The trained vocabulary may be "
                    "too small; add more cleaned corpus text and retrain."
                )
        except (KeyError, ValueError, RuntimeError) as exc:
            note = f"Could not compute this analogy: {exc}"

    return AnalogyResponse(
        positive=positive,
        negative=negative,
        model=req.model,
        in_vocab=in_vocab,
        subword_fallback=subword_fallback,
        results=results,
        note=note,
        corpus=_corpus_info(bundle),
        mock=False,
    )


def _projection_words(bundle: dict[str, Any], req: ProjectRequest) -> list[str]:
    if req.words:
        seen: set[str] = set()
        words = []
        for word in req.words:
            key = _normalize(word)
            if key and key not in seen:
                seen.add(key)
                words.append(key)
        return words

    meta = bundle.get("meta") or {}
    top_words = meta.get("top_words")
    if isinstance(top_words, list) and top_words:
        return [str(word) for word in top_words[: req.top_n]]
    return list(bundle["word2vec"].wv.index_to_key[: req.top_n])


def project(req: ProjectRequest) -> ProjectResponse:
    bundle = _bundle()
    words = _projection_words(bundle, req)
    wv = bundle[req.model].wv
    vectors = []
    points: list[ProjectPoint] = []
    skipped: list[str] = []
    for word in words:
        in_vocab = word in wv.key_to_index
        vector = _vector(wv, word, req.model)
        if vector is None:
            skipped.append(word)
            continue
        vectors.append(vector)
        points.append(
            ProjectPoint(
                word=word,
                x=0.0,
                y=0.0,
                category=word_category(word),
                in_vocab=in_vocab,
            )
        )

    minimum = 5 if req.method == "tsne" else 3
    if len(points) < minimum:
        raise _http_error(
            422,
            "EMBEDDINGS_PROJECTION_TOO_SMALL",
            (
                f"Need at least {minimum} usable words for {req.method.upper()}, "
                f"but only {len(points)} were found. Add more cleaned corpus text "
                "and retrain the embeddings."
            ),
            available=len(points),
        )

    try:
        import numpy as np
        from sklearn.decomposition import PCA
        from sklearn.manifold import TSNE
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise _dependency_missing() from exc

    matrix = np.asarray(vectors, dtype="float32")
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    matrix = matrix / np.maximum(norms, 1e-12)

    explained: list[float] = []
    if req.method == "pca":
        reducer = PCA(n_components=2, random_state=42)
        coords = reducer.fit_transform(matrix)
        explained = [round(float(value), 4) for value in reducer.explained_variance_ratio_]
    else:
        perplexity = max(2.0, min(30.0, (len(points) - 1) / 3.0))
        reducer = TSNE(
            n_components=2,
            perplexity=perplexity,
            init="pca",
            learning_rate="auto",
            max_iter=750,
            random_state=42,
        )
        coords = reducer.fit_transform(matrix)

    for point, (x, y) in zip(points, coords):
        point.x = round(float(x), 4)
        point.y = round(float(y), 4)

    categories = Counter(point.category for point in points)
    note = None
    if skipped:
        note = (
            f"Skipped {len(skipped)} word(s) with no vector in {req.model}: "
            + ", ".join(skipped[:8])
        )
    return ProjectResponse(
        model=req.model,
        method=req.method,
        points=points,
        explained_variance=explained,
        categories=dict(categories),
        skipped_words=skipped,
        note=note,
        corpus=_corpus_info(bundle),
        mock=False,
    )


def compare(req: CompareRequest) -> CompareResponse:
    bundle = _bundle()
    word = _normalize(req.word)
    models: list[CompareModelResult] = []
    for name in ("fasttext", "word2vec"):
        items, in_vocab, fallback = _neighbors_for(bundle, name, word, req.top_k)
        models.append(
            CompareModelResult(
                model=name,
                in_vocab=in_vocab,
                subword_fallback=fallback,
                neighbors=items,
            )
        )

    fasttext_words = {item.word for item in models[0].neighbors}
    word2vec_words = {item.word for item in models[1].neighbors}
    overlap = [item.word for item in models[0].neighbors if item.word in word2vec_words]
    union = fasttext_words | word2vec_words
    same_top = bool(
        models[0].neighbors
        and models[1].neighbors
        and models[0].neighbors[0].word == models[1].neighbors[0].word
    )
    note = None
    if not models[1].in_vocab:
        note = (
            "Word2Vec has no vector for this word; FastText used character "
            "n-grams to propose neighbours."
        )
    elif not fasttext_words and not word2vec_words:
        note = "No neighbours were found. Add more cleaned corpus text and retrain."
    return CompareResponse(
        word=word,
        models=models,
        overlap=overlap,
        overlap_pct=round(len(overlap) / len(union), 4) if union else 0.0,
        same_top=same_top,
        note=note,
        corpus=_corpus_info(bundle),
        mock=False,
    )
