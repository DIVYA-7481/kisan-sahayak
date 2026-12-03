"""Train and evaluate the intent classifiers.

Run from the repository root:

    python -m scripts.intent                          # TF-IDF + LR baseline and MuRIL
    python -m scripts.intent --no-transformer         # baseline only
    python -m scripts.intent --transformer-model ai4bharat/indic-bert

Reads ``data/intents/intent_seed.tsv``, makes one stratified 80/20 train/test split, trains both
models on the same training rows and writes ``models/intent/tfidf_lr.pkl``,
``models/intent/transformer/`` and ``models/intent/intent_metrics.json``.
"""
from __future__ import annotations

import json
import math
import pickle
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from app.nlp.intent_data import INTENTS, dataset_info, load_seed, prepare, stratified_split, word_tokens

SCHEMA_VERSION = 1
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SEED_FILE = ROOT / "data" / "intents" / "intent_seed.tsv"
DEFAULT_MODEL_DIR = ROOT / "models" / "intent"
METRICS_FILE = "intent_metrics.json"
DEFAULT_TRANSFORMER = "google/muril-base-cased"
MIN_EXAMPLES = 25


class TrainingError(RuntimeError):
    """Raised when the seed dataset cannot produce usable models."""


def build_tfidf(c: float) -> Any:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import FeatureUnion, Pipeline

    # Word n-grams carry the keywords; character n-grams (inside word boundaries) absorb the spelling
    # variation of romanised Hindi ("gehu"/"gehun"/"gehoon") that word features would treat as unrelated.
    features = FeatureUnion([
        ("word", TfidfVectorizer(tokenizer=word_tokens, token_pattern=None, lowercase=False,
                                 ngram_range=(1, 2), sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", preprocessor=prepare, lowercase=False,
                                 ngram_range=(2, 4), sublinear_tf=True)),
    ])
    return Pipeline([("features", features), ("clf", LogisticRegression(C=c, max_iter=2000))])


def evaluate(test: list[dict[str, Any]], probs: list[dict[str, float]], model_name: str) -> dict[str, Any]:
    from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

    labels = list(INTENTS)
    gold = [row["intent"] for row in test]
    pred = [max(labels, key=lambda label: p.get(label, 0.0)) for p in probs]
    precision, recall, f1, support = precision_recall_fscore_support(gold, pred, labels=labels, zero_division=0)
    by_style: dict[str, list[bool]] = {}
    for row, guess in zip(test, pred):
        by_style.setdefault(row["style"], []).append(row["intent"] == guess)
    return {
        "model_name": model_name,
        "available": True,
        "accuracy": round(sum(g == p for g, p in zip(gold, pred)) / len(gold), 4),
        "macro_f1": round(float(f1.mean()), 4),
        "per_class": [
            {"label": label, "precision": round(float(precision[i]), 4), "recall": round(float(recall[i]), 4),
             "f1": round(float(f1[i]), 4), "support": int(support[i])}
            for i, label in enumerate(labels)
        ],
        "confusion": {"labels": labels, "matrix": confusion_matrix(gold, pred, labels=labels).tolist()},
        "misclassified": [
            {"text": row["text"], "expected": row["intent"], "predicted": guess,
             "confidence": round(p[guess], 4), "style": row["style"]}
            for row, guess, p in zip(test, pred, probs) if row["intent"] != guess
        ],
        "accuracy_by_style": {style: round(sum(hits) / len(hits), 4) for style, hits in sorted(by_style.items())},
    }


def cross_validate_tfidf(rows: list[dict[str, Any]], c: float, seed: int, folds: int = 5) -> Optional[dict[str, Any]]:
    from sklearn.model_selection import StratifiedKFold, cross_validate

    smallest = min(sum(row["intent"] == label for row in rows) for label in INTENTS)
    if smallest < folds:
        return None
    result = cross_validate(
        build_tfidf(c), [row["text"] for row in rows], [row["intent"] for row in rows],
        cv=StratifiedKFold(folds, shuffle=True, random_state=seed), scoring=("accuracy", "f1_macro"),
    )
    accuracy = result["test_accuracy"]
    return {
        "folds": folds,
        "accuracy_mean": round(float(accuracy.mean()), 4),
        "accuracy_std": round(float(accuracy.std()), 4),
        "macro_f1_mean": round(float(result["test_f1_macro"].mean()), 4),
    }


def train_transformer(
    train: list[dict[str, Any]], test: list[dict[str, Any]], out_dir: Path, *, model_name: str,
    epochs: int, lr: float, head_lr: float, batch_size: int, max_length: int, seed: int, log: Any = None,
) -> list[dict[str, float]]:
    import torch
    from torch.utils.data import DataLoader
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        DataCollatorWithPadding,
        get_linear_schedule_with_warmup,
        set_seed,
    )

    from app.nlp.intent_transformer import IntentTransformer, encode
    from app.nlp.transformer_utils import restore_output_scale

    set_seed(seed)
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    label2id = {label: i for i, label in enumerate(INTENTS)}
    model = AutoModelForSequenceClassification.from_pretrained(
        model_name, num_labels=len(INTENTS), id2label=dict(enumerate(INTENTS)), label2id=label2id,
    )
    restore_output_scale(model, log)
    features = [{**encode(tokenizer, row["text"], max_length), "labels": label2id[row["intent"]]} for row in train]
    loader = DataLoader(features, batch_size=batch_size, shuffle=True, collate_fn=DataCollatorWithPadding(tokenizer))

    # The new classification layer starts from random weights while the encoder is pretrained, so it gets
    # a larger learning rate (discriminative learning rates).
    encoder_ids = {id(param) for param in model.base_model.parameters()}
    optimizer = torch.optim.AdamW([
        {"params": [p for p in model.parameters() if id(p) in encoder_ids], "lr": lr},
        {"params": [p for p in model.parameters() if id(p) not in encoder_ids], "lr": head_lr},
    ], weight_decay=0.01)
    total_steps = max(1, epochs * math.ceil(len(features) / batch_size))
    scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * total_steps), total_steps)

    model.train()
    for epoch in range(1, epochs + 1):
        running = 0.0
        for batch in loader:
            optimizer.zero_grad()
            loss = model(**batch).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            running += loss.item()
        if log:
            log(f"  transformer epoch {epoch:>2}  loss={running / max(len(loader), 1):.4f}")

    model.config.base_model_name = model_name
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(out_dir))
    tokenizer.save_pretrained(str(out_dir))
    tagger = IntentTransformer(tokenizer, model, model_name)
    return [tagger.predict_proba(row["text"]) for row in test]


def _warning(num_examples: int, num_test: int) -> str:
    return (
        f"Seed dataset of {num_examples} hand-written queries and a test split of {num_test}: one error moves "
        f"accuracy by {100 / num_test:.1f} points. The queries were written by the project team, not collected "
        "from farmers, so expect lower scores on real traffic."
    )


def train_intent(
    seed_file: Path = DEFAULT_SEED_FILE,
    model_dir: Path = DEFAULT_MODEL_DIR,
    *,
    test_frac: float = 0.2,
    seed: int = 42,
    c: float = 10.0,
    transformer: bool = True,
    transformer_model: str = DEFAULT_TRANSFORMER,
    epochs: int = 15,
    lr: float = 5e-5,
    head_lr: float = 1e-3,
    batch_size: int = 16,
    max_length: int = 64,
    log: Any = None,
) -> dict[str, Any]:
    try:
        import sklearn  # noqa: F401
    except ImportError as exc:
        raise TrainingError("scikit-learn is not installed. Install backend/requirements-ml.txt.") from exc
    try:
        rows = load_seed(seed_file)
    except (FileNotFoundError, ValueError) as exc:
        raise TrainingError(str(exc)) from exc
    if len(rows) < MIN_EXAMPLES:
        raise TrainingError(f"Only {len(rows)} seed queries; at least {MIN_EXAMPLES} are needed.")
    train, test = stratified_split(rows, test_frac, seed)
    model_dir.mkdir(parents=True, exist_ok=True)

    if log:
        log(f"Training TF-IDF + LogisticRegression on {len(train)} queries…")
    pipeline = build_tfidf(c).fit([row["text"] for row in train], [row["intent"] for row in train])
    with (model_dir / "tfidf_lr.pkl").open("wb") as handle:
        pickle.dump(pipeline, handle, protocol=pickle.HIGHEST_PROTOCOL)
    classes = [str(label) for label in pipeline.classes_]
    probs = [dict(zip(classes, map(float, p))) for p in pipeline.predict_proba([row["text"] for row in test])]
    tfidf = evaluate(test, probs, f"TF-IDF (word 1-2 + char 2-4) + LogisticRegression (C={c:g})")
    tfidf["cross_validation"] = cross_validate_tfidf(rows, c, seed)
    models: dict[str, Any] = {"tfidf_lr": tfidf}

    transformer_error = None
    transformer_dir = model_dir / "transformer"
    if transformer:
        try:
            if log:
                log(f"Fine-tuning {transformer_model} for {epochs} epochs…")
            probs = train_transformer(
                train, test, transformer_dir, model_name=transformer_model, epochs=epochs, lr=lr,
                head_lr=head_lr, batch_size=batch_size, max_length=max_length, seed=seed, log=log,
            )
            models["muril"] = evaluate(test, probs, transformer_model)
        except ImportError:
            transformer_error = "PyTorch/transformers are not installed; install backend/requirements-ml.txt."
        except Exception as exc:  # download failures, tokenizer issues, out-of-memory
            transformer_error = f"{type(exc).__name__}: {exc}"
    else:
        transformer_error = "Skipped with --no-transformer."
    if transformer_error and transformer_dir.exists():
        # A model left over from an earlier run would be served by the API without matching metrics.
        shutil.rmtree(transformer_dir)

    metrics = {
        "schema_version": SCHEMA_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed_file": str(seed_file),
        "params": {"seed": seed, "test_frac": test_frac, "C": c},
        "dataset": dataset_info(rows, train, test),
        "models": models,
        "transformer_error": transformer_error,
        "warning": _warning(len(rows), len(test)),
    }
    (model_dir / METRICS_FILE).write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return metrics


def format_summary(metrics: dict[str, Any]) -> str:
    data = metrics["dataset"]
    lines = [f"{data['num_examples']} queries ({data['train_examples']} train / {data['test_examples']} test)."]
    for key, result in metrics["models"].items():
        lines.append(f"{key:<9} accuracy={result['accuracy']:.3f} macro-F1={result['macro_f1']:.3f} "
                     f"errors={len(result['misclassified'])}  ({result['model_name']})")
        cv = result.get("cross_validation")
        if cv:
            lines.append(f"          {cv['folds']}-fold CV accuracy {cv['accuracy_mean']:.3f} ± {cv['accuracy_std']:.3f}, "
                         f"macro-F1 {cv['macro_f1_mean']:.3f}")
    if metrics.get("transformer_error"):
        lines.append(f"Transformer not trained: {metrics['transformer_error']}")
    lines.append(f"Warning: {metrics['warning']}")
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

    parser = argparse.ArgumentParser(description="Train the Kisan Sahayak intent classifiers.")
    parser.add_argument("--seed-file", type=Path, default=DEFAULT_SEED_FILE)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--test-frac", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--C", type=float, default=10.0, help="inverse L2 strength of the logistic regression")
    parser.add_argument("--no-transformer", action="store_true")
    parser.add_argument("--transformer-model", default=DEFAULT_TRANSFORMER,
                        help="HuggingFace model id (default google/muril-base-cased)")
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--lr", type=float, default=5e-5, help="encoder learning rate")
    parser.add_argument("--head-lr", type=float, default=1e-3, help="classification-head learning rate")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=64)
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        metrics = train_intent(
            args.seed_file, args.model_dir, test_frac=args.test_frac, seed=args.seed, c=args.C,
            transformer=not args.no_transformer, transformer_model=args.transformer_model, epochs=args.epochs,
            lr=args.lr, head_lr=args.head_lr, batch_size=args.batch_size, max_length=args.max_length, log=print,
        )
    except TrainingError as exc:
        print(f"Failed: {exc}", file=sys.stderr)
        return 1
    print(format_summary(metrics))
    print(f"Models: {args.model_dir}")
    return 0
