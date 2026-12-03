"""Train n-gram (unigram to 4-gram) and LSTM language models on the cleaned corpus.

Run from the repository root:

    python -m scripts.lm
    python -m scripts.lm --smoothing addk --add-k 0.05 --epochs 40

The script reads ``data/cleaned/docs.jsonl``, splits sentences 80/10/10 into
train/validation/test with a fixed seed, builds one shared vocabulary from the
training split, trains every model and writes ``models/lm/`` plus
``lm_meta.json`` (held-out perplexities and the LSTM loss curve).
"""
from __future__ import annotations

import copy
import json
import math
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

from app.nlp.hindi_text import split_sentences
from app.nlp.ngram import NGramLM, build_vocab, lm_tokens

SCHEMA_VERSION = 1
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DOCS = ROOT / "data" / "cleaned" / "docs.jsonl"
DEFAULT_MODEL_DIR = ROOT / "models" / "lm"
META_FILENAME = "lm_meta.json"
NGRAM_ORDERS = {"unigram": 1, "bigram": 2, "trigram": 3, "fourgram": 4}
SMALL_CORPUS_TOKENS = 5000
MIN_SENTENCES = 10


class TrainingError(RuntimeError):
    """Raised when the corpus cannot produce usable language models."""


def read_sentences(docs_path: Path) -> tuple[list[list[str]], int]:
    if not docs_path.exists():
        raise TrainingError(
            f"Cleaned corpus not found at {docs_path}. Run `python -m scripts.corpus build` first."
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
            for sentence in split_sentences(str(doc.get("text") or "")):
                tokens = lm_tokens(sentence)
                if tokens:
                    sentences.append(tokens)
    return sentences, num_docs


def split_three_ways(
    sentences: Sequence[list[str]], seed: int, val_frac: float = 0.1, test_frac: float = 0.1,
) -> tuple[list[list[str]], list[list[str]], list[list[str]]]:
    order = list(range(len(sentences)))
    random.Random(seed).shuffle(order)
    n_test = max(1, round(len(order) * test_frac))
    n_val = max(1, round(len(order) * val_frac))
    test = [sentences[i] for i in order[:n_test]]
    val = [sentences[i] for i in order[n_test:n_test + n_val]]
    train = [sentences[i] for i in order[n_test + n_val:]]
    return train, val, test


def _ppl(value: float) -> float:
    return round(value, 3) if math.isfinite(value) else float("inf")


def train_ngrams(
    train: list[list[str]], val: list[list[str]], test: list[list[str]], vocab: list[str],
    *, smoothing: str, discount: float, add_k: float,
) -> tuple[dict[str, NGramLM], list[dict[str, Any]]]:
    models: dict[str, NGramLM] = {}
    rows = []
    for name, order in NGRAM_ORDERS.items():
        model = NGramLM(order, vocab, smoothing=smoothing, discount=discount, k=add_k).fit(train)
        models[name] = model
        rows.append({
            "model": name,
            "kind": "ngram",
            "order": order,
            "smoothing": model.smoothing_label,
            "train_perplexity": _ppl(model.perplexity(train)),
            "val_perplexity": _ppl(model.perplexity(val)),
            "test_perplexity": _ppl(model.perplexity(test)),
            "num_ngrams": model.num_ngrams,
            "num_params": None,
        })
    return models, rows


def train_lstm(
    train: list[list[str]], val: list[list[str]], test: list[list[str]], vocab: list[str],
    *, emb_dim: int, hidden_dim: int, num_layers: int, dropout: float, epochs: int,
    lr: float, batch_size: int, patience: int, seed: int, log: Any = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], int, dict[str, Any]]:
    import torch
    from torch import nn

    from app.nlp.neural_lm import LSTMLanguageModel, NeuralLM, build_itos
    from app.nlp.ngram import BOS, EOS, UNK

    torch.manual_seed(seed)
    itos = build_itos(vocab)
    stoi = {token: index for index, token in enumerate(itos)}
    config = {"emb_dim": emb_dim, "hidden_dim": hidden_dim, "num_layers": num_layers, "dropout": dropout}
    model = LSTMLanguageModel(len(itos), **config)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss(ignore_index=-100, reduction="sum")

    def encode(sentence: Sequence[str]) -> tuple[list[int], list[int]]:
        ids = [stoi.get(token, stoi[UNK]) for token in sentence]
        return [stoi[BOS]] + ids, ids + [stoi[EOS]]

    def batches(data: list[list[str]], shuffle: bool, rng: random.Random):
        order = list(range(len(data)))
        if shuffle:
            rng.shuffle(order)
        for start in range(0, len(order), batch_size):
            pairs = [encode(data[i]) for i in order[start:start + batch_size]]
            width = max(len(inp) for inp, _ in pairs)
            inputs = torch.zeros(len(pairs), width, dtype=torch.long)
            targets = torch.full((len(pairs), width), -100, dtype=torch.long)
            for row, (inp, tgt) in enumerate(pairs):
                inputs[row, :len(inp)] = torch.tensor(inp)
                targets[row, :len(tgt)] = torch.tensor(tgt)
            yield inputs, targets

    def mean_loss(data: list[list[str]]) -> float:
        model.eval()
        total, count = 0.0, 0
        with torch.no_grad():
            for inputs, targets in batches(data, False, rng):
                logits = model(inputs)
                total += loss_fn(logits.reshape(-1, logits.size(-1)), targets.reshape(-1)).item()
                count += int((targets != -100).sum())
        return total / max(count, 1)

    rng = random.Random(seed)
    history: list[dict[str, Any]] = []
    best_loss, best_epoch, best_state, stale = float("inf"), 0, None, 0
    for epoch in range(1, epochs + 1):
        model.train()
        total, count = 0.0, 0
        for inputs, targets in batches(train, True, rng):
            optimizer.zero_grad()
            logits = model(inputs)
            loss = loss_fn(logits.reshape(-1, logits.size(-1)), targets.reshape(-1))
            tokens = int((targets != -100).sum())
            (loss / tokens).backward()
            # LSTMs on tiny batches spike easily; clipping keeps one bad batch from wrecking the weights.
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total += loss.item()
            count += tokens
        train_loss = total / max(count, 1)
        val_loss = mean_loss(val)
        history.append({
            "epoch": epoch,
            "train_loss": round(train_loss, 4),
            "val_loss": round(val_loss, 4),
            "val_perplexity": round(math.exp(val_loss), 3),
        })
        if log:
            log(f"  epoch {epoch:>3}  train_loss={train_loss:.4f}  val_loss={val_loss:.4f}")
        if val_loss < best_loss:
            best_loss, best_epoch, stale = val_loss, epoch, 0
            best_state = copy.deepcopy(model.state_dict())
        else:
            stale += 1
            if patience and stale >= patience:
                break

    checkpoint = {"config": config, "itos": itos, "state_dict": best_state or model.state_dict()}
    wrapper = NeuralLM(checkpoint)
    num_params = sum(p.numel() for p in model.parameters())
    row = {
        "model": "lstm",
        "kind": "neural",
        "order": None,
        "smoothing": f"LSTM {num_layers}x{hidden_dim}, emb {emb_dim}, dropout {dropout:g}",
        "train_perplexity": _ppl(wrapper.perplexity(train)),
        "val_perplexity": _ppl(wrapper.perplexity(val)),
        "test_perplexity": _ppl(wrapper.perplexity(test)),
        "num_ngrams": None,
        "num_params": num_params,
    }
    return checkpoint, history, best_epoch, row


def _warning(train_tokens: int) -> Optional[str]:
    if train_tokens >= SMALL_CORPUS_TOKENS:
        return None
    return (
        f"Small training corpus: {train_tokens} training tokens. Perplexities are illustrative and "
        f"the test split is tiny; add more cleaned Hindi text (recommended: at least "
        f"{SMALL_CORPUS_TOKENS} tokens) and retrain."
    )


def train_language_models(
    docs_path: Path = DEFAULT_DOCS,
    model_dir: Path = DEFAULT_MODEL_DIR,
    *,
    min_count: int = 2,
    smoothing: str = "kn",
    discount: float = 0.75,
    add_k: float = 0.1,
    seed: int = 42,
    neural: bool = True,
    emb_dim: int = 64,
    hidden_dim: int = 128,
    num_layers: int = 1,
    dropout: float = 0.3,
    epochs: int = 30,
    lr: float = 0.003,
    batch_size: int = 16,
    patience: int = 5,
    log: Any = None,
) -> dict[str, Any]:
    if min_count < 1:
        raise TrainingError("--min-count must be at least 1.")
    if smoothing not in ("kn", "addk"):
        raise TrainingError("--smoothing must be 'kn' or 'addk'.")

    sentences, num_docs = read_sentences(docs_path)
    if len(sentences) < MIN_SENTENCES:
        raise TrainingError(
            f"The cleaned corpus has only {len(sentences)} sentences; at least {MIN_SENTENCES} are "
            "needed for a train/validation/test split. Add text and rerun `python -m scripts.corpus build`."
        )
    train, val, test = split_three_ways(sentences, seed)
    vocab = build_vocab(train, min_count=min_count)
    vocab_set = set(vocab)
    test_tokens = [token for sentence in test for token in sentence]
    test_oov = sum(1 for token in test_tokens if token not in vocab_set) / max(len(test_tokens), 1)
    train_tokens = sum(len(sentence) for sentence in train)

    model_dir.mkdir(parents=True, exist_ok=True)
    models, evaluation = train_ngrams(train, val, test, vocab, smoothing=smoothing,
                                      discount=discount, add_k=add_k)
    files = {}
    for name, model in models.items():
        path = model_dir / f"{name}.pkl"
        model.save(path)
        files[name] = path.name

    history: list[dict[str, Any]] = []
    best_epoch = None
    neural_error = None
    lstm_path = model_dir / "lstm.pt"
    if neural:
        try:
            import torch
        except ImportError:
            neural_error = "PyTorch is not installed; install backend/requirements-ml.txt to train the LSTM."
        else:
            checkpoint, history, best_epoch, row = train_lstm(
                train, val, test, vocab, emb_dim=emb_dim, hidden_dim=hidden_dim,
                num_layers=num_layers, dropout=dropout, epochs=epochs, lr=lr,
                batch_size=batch_size, patience=patience, seed=seed, log=log,
            )
            checkpoint["history"] = history
            torch.save(checkpoint, lstm_path)
            files["lstm"] = lstm_path.name
            evaluation.append(row)
    if "lstm" not in files and lstm_path.exists():
        lstm_path.unlink()  # never serve an LSTM trained on an older vocabulary

    warning = _warning(train_tokens)
    metadata = {
        "schema_version": SCHEMA_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "docs_path": str(docs_path),
        "params": {
            "min_count": min_count, "smoothing": smoothing, "discount": discount, "add_k": add_k,
            "seed": seed, "split": [0.8, 0.1, 0.1],
            "lstm": {"emb_dim": emb_dim, "hidden_dim": hidden_dim, "num_layers": num_layers,
                     "dropout": dropout, "epochs": epochs, "lr": lr, "batch_size": batch_size,
                     "patience": patience} if neural else None,
        },
        "corpus": {
            "num_docs": num_docs,
            "num_sentences": len(sentences),
            "train_sentences": len(train),
            "val_sentences": len(val),
            "test_sentences": len(test),
            "train_tokens": train_tokens,
            "vocab_size": len(vocab),
            "test_oov_rate": round(test_oov, 4),
            "small_corpus": warning is not None,
            "warning": warning,
        },
        "evaluation": evaluation,
        "loss_curve": history,
        "best_epoch": best_epoch,
        "models": files,
        "neural_error": neural_error,
    }
    (model_dir / META_FILENAME).write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return metadata


def format_summary(metadata: dict[str, Any]) -> str:
    corpus = metadata["corpus"]
    lines = [
        f"Split: {corpus['train_sentences']} train / {corpus['val_sentences']} val / "
        f"{corpus['test_sentences']} test sentences; vocabulary {corpus['vocab_size']} "
        f"(test OOV rate {corpus['test_oov_rate']:.1%}).",
        f"{'model':<10}{'train':>10}{'val':>10}{'test':>10}",
    ]
    for row in metadata["evaluation"]:
        lines.append(
            f"{row['model']:<10}{row['train_perplexity']:>10.2f}{row['val_perplexity']:>10.2f}"
            f"{row['test_perplexity']:>10.2f}"
        )
    if metadata.get("best_epoch"):
        lines.append(f"LSTM best epoch: {metadata['best_epoch']} of {len(metadata['loss_curve'])}.")
    if metadata.get("neural_error"):
        lines.append(f"LSTM skipped: {metadata['neural_error']}")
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

    parser = argparse.ArgumentParser(description="Train n-gram and LSTM language models.")
    parser.add_argument("--docs", type=Path, default=DEFAULT_DOCS, help="cleaned docs.jsonl")
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR, help="output directory")
    parser.add_argument("--min-count", type=int, default=2, help="rarer training words become <unk> (default 2)")
    parser.add_argument("--smoothing", choices=["kn", "addk"], default="kn", help="smoothing for orders 2-4")
    parser.add_argument("--discount", type=float, default=0.75, help="Kneser-Ney discount D (default 0.75)")
    parser.add_argument("--add-k", type=float, default=0.1, help="k for add-k smoothing (default 0.1)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-neural", action="store_true", help="skip the LSTM")
    parser.add_argument("--emb-dim", type=int, default=64)
    parser.add_argument("--hidden-dim", type=int, default=128)
    parser.add_argument("--layers", type=int, default=1)
    parser.add_argument("--dropout", type=float, default=0.3)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--lr", type=float, default=0.003)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--patience", type=int, default=5, help="early-stopping patience in epochs (0 = off)")
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        metadata = train_language_models(
            args.docs, args.model_dir, min_count=args.min_count, smoothing=args.smoothing,
            discount=args.discount, add_k=args.add_k, seed=args.seed, neural=not args.no_neural,
            emb_dim=args.emb_dim, hidden_dim=args.hidden_dim, num_layers=args.layers,
            dropout=args.dropout, epochs=args.epochs, lr=args.lr, batch_size=args.batch_size,
            patience=args.patience, log=print,
        )
    except TrainingError as exc:
        print(f"Training failed: {exc}", file=sys.stderr)
        return 1
    print(format_summary(metadata))
    print(f"Models: {args.model_dir}")
    return 0
