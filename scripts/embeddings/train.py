"""Train FastText and Word2Vec vectors on the cleaned Hindi corpus.

Run from the repository root:

    python -m scripts.embeddings
    python -m scripts.embeddings --dim 100 --window 5 --min-count 1

The script reads ``data/cleaned/docs.jsonl`` (produced by
``python -m scripts.corpus build``), trains both gensim models on the same
sentence stream, and writes the models plus ``embeddings_meta.json`` to
``models/``. The API reads those files at request time.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from app.nlp.hindi_text import is_word_token, split_sentences, tokenize

SCHEMA_VERSION = 1
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DOCS = ROOT / "data" / "cleaned" / "docs.jsonl"
DEFAULT_MODEL_DIR = ROOT / "models"
META_FILENAME = "embeddings_meta.json"
SMALL_CORPUS_TOKENS = 5000
SMALL_CORPUS_VOCAB = 100


class TrainingError(RuntimeError):
    """Raised when the corpus cannot produce usable vectors."""


def read_training_sentences(docs_path: Path) -> tuple[list[list[str]], int]:
    """Read docs.jsonl and return casefolded word-token sentences plus doc count."""
    if not docs_path.exists():
        raise TrainingError(
            f"Cleaned corpus not found at {docs_path}. Run "
            "`python -m scripts.corpus build` first."
        )

    sentences: list[list[str]] = []
    num_docs = 0
    with docs_path.open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                doc = json.loads(line)
            except json.JSONDecodeError as exc:
                raise TrainingError(f"Invalid JSONL in {docs_path}: {exc}") from exc
            if not isinstance(doc, dict):
                continue
            num_docs += 1
            text = str(doc.get("text") or "")
            for sentence in split_sentences(text):
                tokens = [
                    token.casefold()
                    for token in tokenize(sentence)
                    if is_word_token(token)
                ]
                if tokens:
                    sentences.append(tokens)
    return sentences, num_docs


def _small_corpus_warning(num_tokens: int, vocab_size: int) -> str | None:
    if num_tokens >= SMALL_CORPUS_TOKENS and vocab_size >= SMALL_CORPUS_VOCAB:
        return None
    return (
        f"Small training corpus: {num_tokens} tokens and {vocab_size} vocabulary "
        f"items. Neighbours are illustrative only; add more cleaned text for "
        f"meaningful vectors (recommended: at least {SMALL_CORPUS_TOKENS} tokens)."
    )


def train_embeddings(
    docs_path: Path = DEFAULT_DOCS,
    model_dir: Path = DEFAULT_MODEL_DIR,
    *,
    dim: int = 100,
    window: int = 5,
    min_count: int = 1,
    epochs: int = 30,
    sg: int = 1,
    seed: int = 42,
    workers: int = 1,
) -> dict:
    """Train and save both models. Returns the metadata payload."""
    if dim < 10 or dim > 500:
        raise TrainingError("--dim must be between 10 and 500.")
    if window < 1:
        raise TrainingError("--window must be at least 1.")
    if min_count < 1:
        raise TrainingError("--min-count must be at least 1.")
    if epochs < 1:
        raise TrainingError("--epochs must be at least 1.")

    sentences, num_docs = read_training_sentences(docs_path)
    num_sentences = len(sentences)
    num_tokens = sum(len(sentence) for sentence in sentences)
    if num_sentences < 2 or num_tokens < 20:
        raise TrainingError(
            "The cleaned corpus is too small to train embeddings "
            f"({num_docs} documents, {num_sentences} sentences, {num_tokens} tokens). "
            "Add text to data/samples (or data/raw) and rerun "
            "`python -m scripts.corpus build`."
        )

    try:
        from gensim.models import FastText, Word2Vec
    except ImportError as exc:  # pragma: no cover - exercised on machines without ML extras
        raise TrainingError(
            "gensim is not installed. Install the ML extras with "
            "`pip install -r backend/requirements-ml.txt`."
        ) from exc

    model_dir.mkdir(parents=True, exist_ok=True)
    word2vec = Word2Vec(
        sentences,
        vector_size=dim,
        window=window,
        min_count=min_count,
        workers=workers,
        sg=sg,
        epochs=epochs,
        seed=seed,
    )
    fasttext = FastText(
        sentences,
        vector_size=dim,
        window=window,
        min_count=min_count,
        workers=workers,
        sg=sg,
        epochs=epochs,
        seed=seed,
        min_n=3,
        max_n=5,
    )

    vocab_size = len(word2vec.wv)
    if vocab_size < 2:
        raise TrainingError(
            "The trained vocabulary has fewer than two words after min_count="
            f"{min_count}. Lower --min-count or add more corpus text."
        )

    word2vec_path = model_dir / "word2vec.model"
    fasttext_path = model_dir / "fasttext.model"
    word2vec.save(str(word2vec_path))
    fasttext.save(str(fasttext_path))

    frequency = Counter(token for sentence in sentences for token in sentence)
    top_words = [word for word, _ in frequency.most_common(500)]
    warning = _small_corpus_warning(num_tokens, vocab_size)
    metadata = {
        "schema_version": SCHEMA_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "docs_path": str(docs_path),
        "params": {
            "dim": dim,
            "window": window,
            "min_count": min_count,
            "epochs": epochs,
            "sg": sg,
            "seed": seed,
        },
        "corpus": {
            "num_docs": num_docs,
            "num_sentences": num_sentences,
            "num_tokens": num_tokens,
            "vocab_size": vocab_size,
            "small_corpus": warning is not None,
            "warning": warning,
        },
        "models": {
            "word2vec": {
                "file": word2vec_path.name,
                "vocab_size": len(word2vec.wv),
                "dim": dim,
            },
            "fasttext": {
                "file": fasttext_path.name,
                "vocab_size": len(fasttext.wv),
                "dim": dim,
            },
        },
        "top_words": top_words,
    }
    meta_path = model_dir / META_FILENAME
    meta_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return metadata


def format_summary(metadata: dict) -> str:
    corpus = metadata["corpus"]
    models = metadata["models"]
    lines = [
        f"Trained Word2Vec ({models['word2vec']['vocab_size']} words) and "
        f"FastText ({models['fasttext']['vocab_size']} words) on "
        f"{corpus['num_docs']} docs / {corpus['num_sentences']} sentences / "
        f"{corpus['num_tokens']} tokens.",
        f"Parameters: dim={metadata['params']['dim']}, window={metadata['params']['window']}, "
        f"min_count={metadata['params']['min_count']}, epochs={metadata['params']['epochs']}.",
    ]
    if corpus.get("warning"):
        lines.append(f"Warning: {corpus['warning']}")
    return "\n".join(lines)


def main(argv: Iterable[str] | None = None) -> int:
    import argparse
    import sys

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass

    parser = argparse.ArgumentParser(description="Train FastText and Word2Vec on the cleaned corpus.")
    parser.add_argument("--docs", type=Path, default=DEFAULT_DOCS, help="cleaned docs.jsonl")
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR, help="output directory")
    parser.add_argument("--dim", type=int, default=100, help="vector size (10-500, default 100)")
    parser.add_argument("--window", type=int, default=5, help="context window (default 5)")
    parser.add_argument("--min-count", type=int, default=1, help="minimum word frequency (default 1)")
    parser.add_argument("--epochs", type=int, default=30, help="training epochs (default 30)")
    parser.add_argument("--cbow", action="store_true", help="use CBOW instead of skip-gram")
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        metadata = train_embeddings(
            args.docs,
            args.model_dir,
            dim=args.dim,
            window=args.window,
            min_count=args.min_count,
            epochs=args.epochs,
            sg=0 if args.cbow else 1,
        )
    except TrainingError as exc:
        print(f"Training failed: {exc}", file=sys.stderr)
        return 1

    print(format_summary(metadata))
    print(f"Models: {args.model_dir}")
    return 0
