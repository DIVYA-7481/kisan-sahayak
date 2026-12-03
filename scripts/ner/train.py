"""Train and evaluate the CRF and transformer NER models.

Run from the repository root:

    python -m scripts.ner train                      # gold annotations from the dashboard
    python -m scripts.ner train --transformer-model ai4bharat/indic-bert
    python -m scripts.ner train --no-transformer     # CRF only
    python -m scripts.ner silver                     # gazetteer pre-labels for a smoke test

``train`` reads ``data/annotated/ner_annotations.jsonl`` (written by the
annotation tool), splits sentences 80/20 into train/test with a fixed seed,
trains both models on the same split and writes ``models/ner/crf.pkl``,
``models/ner/transformer/`` and ``models/ner/ner_metrics.json``.

``silver`` labels every corpus sentence with the gazetteer and dosage rule and
writes them to ``data/annotated/silver/``. Silver data is only for checking the
pipeline end to end: the CRF sees the same gazetteer as a feature, so its
scores on silver labels are inflated.
"""
from __future__ import annotations

import json
import math
import pickle
import random
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from app.nlp.gazetteer import suggest_spans
from app.nlp.hindi_text import tokenize_with_spans
from app.nlp.ner_data import (
    ANNOTATIONS_FILE,
    ENTITY_LABELS,
    corpus_sentences,
    label_counts,
    load_annotations,
    load_bio_dataset,
    write_annotations,
)
from app.nlp.ner_eval import evaluate
from app.nlp.ner_features import sentence_features

SCHEMA_VERSION = 1
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ANNOTATIONS = ROOT / "data" / "annotated" / ANNOTATIONS_FILE
DEFAULT_SILVER_DIR = ROOT / "data" / "annotated" / "silver"
DEFAULT_DOCS = ROOT / "data" / "cleaned" / "docs.jsonl"
DEFAULT_MODEL_DIR = ROOT / "models" / "ner"
METRICS_FILE = "ner_metrics.json"
DEFAULT_TRANSFORMER = "google/muril-base-cased"
MIN_SENTENCES = 10
TARGET_SENTENCES = 300


class TrainingError(RuntimeError):
    """Raised when the annotations cannot produce usable NER models."""


def build_silver(docs_path: Path = DEFAULT_DOCS, out_dir: Path = DEFAULT_SILVER_DIR) -> dict[str, Any]:
    if not docs_path.exists():
        raise TrainingError(f"Cleaned corpus not found at {docs_path}. Run `python -m scripts.corpus build` first.")
    records: dict[str, dict[str, Any]] = {}
    for sentence in corpus_sentences(docs_path):
        token_spans = tokenize_with_spans(sentence["text"])
        tokens = [token for token, _, _ in token_spans]
        spans = [
            {"start": token_spans[start][1], "end": token_spans[end - 1][2], "label": label,
             "text": sentence["text"][token_spans[start][1]:token_spans[end - 1][2]]}
            for start, end, label in suggest_spans(tokens)
        ]
        records[sentence["id"]] = {
            "id": sentence["id"], "doc_id": sentence["doc_id"], "text": sentence["text"], "spans": spans,
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "silver": True,
        }
    files = write_annotations(records, out_dir)
    return {"sentences": len(records), "label_counts": label_counts(records.values()), "files": files}


def split_dataset(dataset: list[dict[str, Any]], test_frac: float, seed: int):
    order = list(range(len(dataset)))
    random.Random(seed).shuffle(order)
    n_test = max(2, round(len(order) * test_frac))
    return [dataset[i] for i in order[n_test:]], [dataset[i] for i in order[:n_test]]


def train_crf(train: list[dict[str, Any]], *, c1: float, c2: float, max_iterations: int) -> Any:
    try:
        import sklearn_crfsuite
    except ImportError as exc:
        raise TrainingError("sklearn-crfsuite is not installed. Install backend/requirements-ml.txt.") from exc
    crf = sklearn_crfsuite.CRF(
        algorithm="lbfgs", c1=c1, c2=c2, max_iterations=max_iterations, all_possible_transitions=True,
    )
    crf.fit([sentence_features(item["tokens"]) for item in train], [item["tags"] for item in train])
    return crf


def train_transformer(
    train: list[dict[str, Any]], test: list[dict[str, Any]], out_dir: Path, *, model_name: str,
    epochs: int, lr: float, head_lr: float, batch_size: int, max_length: int, seed: int, log: Any = None,
) -> list[list[str]]:
    import torch
    from torch.utils.data import DataLoader
    from transformers import (
        AutoModelForTokenClassification,
        DataCollatorForTokenClassification,
        get_linear_schedule_with_warmup,
        set_seed,
    )

    from app.nlp.ner_transformer import TAGS, TransformerTagger, encode_words, load_tokenizer
    from app.nlp.transformer_utils import restore_output_scale

    set_seed(seed)
    tokenizer = load_tokenizer(model_name)
    model = AutoModelForTokenClassification.from_pretrained(
        model_name, num_labels=len(TAGS),
        id2label=dict(enumerate(TAGS)), label2id={tag: i for i, tag in enumerate(TAGS)},
    )
    restore_output_scale(model, log)
    features = [encode_words(tokenizer, item["tokens"], item["tags"], max_length) for item in train]
    loader = DataLoader(features, batch_size=batch_size, shuffle=True,
                        collate_fn=DataCollatorForTokenClassification(tokenizer))
    # The classification head starts from random weights while the encoder is pretrained; a few dozen
    # steps at encoder-sized learning rates barely move it.
    encoder_ids = {id(param) for param in model.base_model.parameters()}
    encoder = [param for param in model.parameters() if id(param) in encoder_ids]
    head = [param for param in model.parameters() if id(param) not in encoder_ids]
    optimizer = torch.optim.AdamW(
        [{"params": encoder, "lr": lr}, {"params": head, "lr": head_lr}], weight_decay=0.01,
    )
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
    tagger = TransformerTagger(tokenizer, model, model_name)
    return [tagger.predict(item["tokens"])[0] for item in test]


def _warning(num_sentences: int, silver: bool) -> Optional[str]:
    parts = []
    if silver:
        parts.append(
            "Trained and evaluated on silver gazetteer labels: the CRF uses the same gazetteer as a "
            "feature, so its scores are inflated. Annotate gold sentences in the NER studio and retrain."
        )
    if num_sentences < TARGET_SENTENCES:
        parts.append(
            f"Only {num_sentences} annotated sentences (target {TARGET_SENTENCES}-500); the test split is "
            "small and per-label scores are unstable."
        )
    return " ".join(parts) or None


def train_ner(
    annotations_path: Path = DEFAULT_ANNOTATIONS,
    model_dir: Path = DEFAULT_MODEL_DIR,
    *,
    test_frac: float = 0.2,
    seed: int = 42,
    c1: float = 0.1,
    c2: float = 0.1,
    max_iterations: int = 200,
    transformer: bool = True,
    transformer_model: str = DEFAULT_TRANSFORMER,
    epochs: int = 20,
    lr: float = 5e-5,
    head_lr: float = 1e-3,
    batch_size: int = 8,
    max_length: int = 128,
    log: Any = None,
) -> dict[str, Any]:
    if not annotations_path.exists():
        raise TrainingError(
            f"No annotations at {annotations_path}. Annotate sentences in the NER studio, or run "
            "`python -m scripts.ner silver` and pass --annotations data/annotated/silver/ner_annotations.jsonl."
        )
    records = load_annotations(annotations_path)
    dataset = load_bio_dataset(annotations_path)
    if len(dataset) < MIN_SENTENCES:
        raise TrainingError(f"Only {len(dataset)} annotated sentences; at least {MIN_SENTENCES} are needed.")
    silver = any(record.get("silver") for record in records.values())
    train, test = split_dataset(dataset, test_frac, seed)
    gold_tags = [item["tags"] for item in test]

    model_dir.mkdir(parents=True, exist_ok=True)
    if log:
        log(f"Training CRF on {len(train)} sentences…")
    crf = train_crf(train, c1=c1, c2=c2, max_iterations=max_iterations)
    with (model_dir / "crf.pkl").open("wb") as handle:
        pickle.dump(crf, handle, protocol=pickle.HIGHEST_PROTOCOL)
    crf_pred = crf.predict([sentence_features(item["tokens"]) for item in test])
    models: dict[str, Any] = {
        "crf": {
            "model_name": f"CRF (L-BFGS, c1={c1:g}, c2={c2:g})",
            "available": True,
            **evaluate(gold_tags, crf_pred),
        }
    }

    transformer_error = None
    transformer_dir = model_dir / "transformer"
    if transformer:
        try:
            if log:
                log(f"Fine-tuning {transformer_model} for {epochs} epochs…")
            pred = train_transformer(
                train, test, transformer_dir, model_name=transformer_model, epochs=epochs, lr=lr,
                head_lr=head_lr, batch_size=batch_size, max_length=max_length, seed=seed, log=log,
            )
            models["transformer"] = {"model_name": transformer_model, "available": True,
                                     **evaluate(gold_tags, pred)}
        except ImportError:
            transformer_error = "PyTorch/transformers are not installed; install backend/requirements-ml.txt."
        except Exception as exc:  # download failures, tokenizer issues, out-of-memory
            transformer_error = f"{type(exc).__name__}: {exc}"
    else:
        transformer_error = "Skipped with --no-transformer."
    if transformer_error and transformer_dir.exists():
        # A model left over from an earlier run would be served by the API without matching metrics.
        shutil.rmtree(transformer_dir)

    all_records = list(records.values())
    test_ids = {item["id"] for item in test}
    metrics = {
        "schema_version": SCHEMA_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "annotations_path": str(annotations_path),
        "silver": silver,
        "dataset": {
            "num_sentences": len(dataset),
            "train_sentences": len(train),
            "test_sentences": len(test),
            "num_entities": sum(len(record.get("spans") or []) for record in all_records),
            "label_counts": label_counts(all_records),
            "test_label_counts": label_counts(record for record in all_records if record["id"] in test_ids),
        },
        "models": models,
        "transformer_error": transformer_error,
        "warning": _warning(len(dataset), silver),
        "labels": list(ENTITY_LABELS),
    }
    (model_dir / METRICS_FILE).write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return metrics


def format_summary(metrics: dict[str, Any]) -> str:
    data = metrics["dataset"]
    lines = [
        f"{data['num_sentences']} sentences ({data['train_sentences']} train / {data['test_sentences']} test), "
        f"{data['num_entities']} entities.",
    ]
    for name, result in metrics["models"].items():
        micro = result["micro"]
        lines.append(
            f"{name:<12} P={micro['precision']:.3f} R={micro['recall']:.3f} F1={micro['f1']:.3f} "
            f"token-acc={result['token_accuracy']:.3f}  ({result['model_name']})"
        )
    if metrics.get("transformer_error"):
        lines.append(f"Transformer not trained: {metrics['transformer_error']}")
    if metrics.get("warning"):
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

    parser = argparse.ArgumentParser(description="Kisan Sahayak NER tools.")
    sub = parser.add_subparsers(dest="command", required=True)

    silver = sub.add_parser("silver", help="pre-label corpus sentences with the gazetteer")
    silver.add_argument("--docs", type=Path, default=DEFAULT_DOCS)
    silver.add_argument("--out-dir", type=Path, default=DEFAULT_SILVER_DIR)

    train = sub.add_parser("train", help="train and evaluate the CRF and transformer")
    train.add_argument("--annotations", type=Path, default=DEFAULT_ANNOTATIONS)
    train.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    train.add_argument("--test-frac", type=float, default=0.2)
    train.add_argument("--seed", type=int, default=42)
    train.add_argument("--c1", type=float, default=0.1, help="CRF L1 regularisation")
    train.add_argument("--c2", type=float, default=0.1, help="CRF L2 regularisation")
    train.add_argument("--max-iterations", type=int, default=200)
    train.add_argument("--no-transformer", action="store_true")
    train.add_argument("--transformer-model", default=DEFAULT_TRANSFORMER,
                       help="HuggingFace model id (default google/muril-base-cased)")
    train.add_argument("--epochs", type=int, default=20)
    train.add_argument("--lr", type=float, default=5e-5, help="encoder learning rate")
    train.add_argument("--head-lr", type=float, default=1e-3, help="classification-head learning rate")
    train.add_argument("--batch-size", type=int, default=8)
    train.add_argument("--max-length", type=int, default=128)
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        if args.command == "silver":
            result = build_silver(args.docs, args.out_dir)
            print(f"Silver-labelled {result['sentences']} sentences: {result['label_counts']}")
            print(f"Files: {result['files']['annotations']}")
            return 0
        metrics = train_ner(
            args.annotations, args.model_dir, test_frac=args.test_frac, seed=args.seed, c1=args.c1,
            c2=args.c2, max_iterations=args.max_iterations, transformer=not args.no_transformer,
            transformer_model=args.transformer_model, epochs=args.epochs, lr=args.lr, head_lr=args.head_lr,
            batch_size=args.batch_size, max_length=args.max_length, log=print,
        )
    except TrainingError as exc:
        print(f"Failed: {exc}", file=sys.stderr)
        return 1
    print(format_summary(metrics))
    print(f"Models: {args.model_dir}")
    return 0
