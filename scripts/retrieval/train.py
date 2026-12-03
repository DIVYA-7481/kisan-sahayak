"""Build the retrieval knowledge base and index, then evaluate the three retrievers.

Run from the repository root:

    python -m scripts.retrieval                  # KB + FAISS index + evaluation of all three methods
    python -m scripts.retrieval --lexical-only   # KB + TF-IDF only (no model downloads)

Reads ``data/cleaned/docs.jsonl`` and ``data/retrieval/{kcc_seed,eval_questions}.jsonl``, writes
``data/cleaned/kb.jsonl`` and ``models/retrieval/{faiss.index, meta.json, retrieval_metrics.json}``.
The encoder and reranker are pretrained and are not fine-tuned, so "building" is encoding the KB once.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from app.nlp.retrieval import (
    INDEX_FILE,
    META_FILE,
    METRICS_FILE,
    RERANK_DEPTH,
    EmbeddingRetriever,
    RerankRetriever,
    Retriever,
    TfidfRetriever,
    file_sha256,
    make_index,
    passage_text,
)
from app.nlp.retrieval_eval import evaluate
from app.nlp.retrieval_kb import build_kb, load_eval, read_jsonl, write_kb

SCHEMA_VERSION = 1
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DOCS = ROOT / "data" / "cleaned" / "docs.jsonl"
DEFAULT_SEED = ROOT / "data" / "retrieval" / "kcc_seed.jsonl"
DEFAULT_EVAL = ROOT / "data" / "retrieval" / "eval_questions.jsonl"
DEFAULT_KB = ROOT / "data" / "cleaned" / "kb.jsonl"
DEFAULT_MODEL_DIR = ROOT / "models" / "retrieval"
DEFAULT_ENCODER = "intfloat/multilingual-e5-small"
DEFAULT_RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"


class BuildError(RuntimeError):
    """Raised when the inputs cannot produce a usable knowledge base."""


def _remove(*paths: Path) -> None:
    for path in paths:
        path.unlink(missing_ok=True)


def _warning(kb: list[dict[str, Any]], questions: int) -> str:
    origin = Counter(entry["origin"] for entry in kb)
    return (
        f"Knowledge base of {len(kb)} entries ({origin['seed']} hand-written seed Q&A, {origin['advisory']} "
        f"advisory lines, {origin['kcc']} KCC rows) and {questions} evaluation questions: one miss moves "
        f"Recall@1 by {100 / questions:.1f} points. The seed answers and the questions were both written by "
        "the project team rather than collected from the Kisan Call Centre, which favours lexical overlap, "
        "so expect lower scores on real farmer queries."
    )


def build_retrieval(
    docs_file: Path = DEFAULT_DOCS,
    seed_file: Path = DEFAULT_SEED,
    eval_file: Path = DEFAULT_EVAL,
    kb_file: Path = DEFAULT_KB,
    model_dir: Path = DEFAULT_MODEL_DIR,
    *,
    encoder_name: str = DEFAULT_ENCODER,
    reranker_name: str = DEFAULT_RERANKER,
    dense: bool = True,
    depth: int = RERANK_DEPTH,
    log: Any = None,
) -> dict[str, Any]:
    try:
        import sklearn  # noqa: F401
    except ImportError as exc:
        raise BuildError("scikit-learn is not installed. Install backend/requirements-ml.txt.") from exc
    try:
        docs = read_jsonl(docs_file) if docs_file.exists() else []
        seed = read_jsonl(seed_file) if seed_file.exists() else []
        kb = build_kb(docs, seed)
    except (ValueError, KeyError) as exc:
        raise BuildError(str(exc)) from exc
    if not kb:
        raise BuildError(f"No knowledge-base entries: {docs_file} and {seed_file} are both missing or empty.")
    write_kb(kb, kb_file)
    if log:
        log(f"Knowledge base: {len(kb)} entries -> {kb_file}")
    try:
        questions = load_eval({entry["id"] for entry in kb}, eval_file)
    except (FileNotFoundError, ValueError) as exc:
        raise BuildError(str(exc)) from exc

    model_dir.mkdir(parents=True, exist_ok=True)
    kb_sha = file_sha256(kb_file)
    retrievers: dict[str, Retriever] = {"tfidf": TfidfRetriever(kb)}
    errors: dict[str, str] = {}
    meta: dict[str, Any] = {"encoder": None, "reranker": None, "kb_sha256": kb_sha, "rerank_depth": depth}
    info: dict[str, Any] = {"encoder": None, "reranker": None, "embedding_dim": None, "index": None,
                            "rerank_depth": depth}

    embedding: Optional[EmbeddingRetriever] = None
    _remove(model_dir / INDEX_FILE, model_dir / META_FILE)  # never leave an index from an older KB behind
    if not dense:
        errors["embedding"] = errors["transformer"] = "Skipped with --lexical-only."
    else:
        try:
            import faiss

            from app.nlp.retrieval_transformer import SentenceEncoder

            if log:
                log(f"Encoding {len(kb)} passages with {encoder_name}…")
            encoder = SentenceEncoder(encoder_name)
            vectors = encoder.encode_passages([passage_text(entry) for entry in kb])
            index = make_index(vectors)
            faiss.write_index(index, str(model_dir / INDEX_FILE))
            embedding = EmbeddingRetriever(kb, index, encoder)
            retrievers["embedding"] = embedding
            meta["encoder"] = info["encoder"] = encoder_name
            info.update(embedding_dim=int(vectors.shape[1]), index="FAISS IndexFlatIP (exact)")
        except ImportError as exc:
            errors["embedding"] = errors["transformer"] = f"Missing dependency: {exc}. Install backend/requirements-ml.txt."
        except Exception as exc:  # download failures, out-of-memory
            errors["embedding"] = errors["transformer"] = f"{type(exc).__name__}: {exc}"

    if embedding is not None:
        try:
            from app.nlp.retrieval_transformer import CrossEncoder

            if log:
                log(f"Loading reranker {reranker_name}…")
            retrievers["transformer"] = RerankRetriever(kb, embedding, CrossEncoder(reranker_name), depth)
            meta["reranker"] = info["reranker"] = reranker_name
        except Exception as exc:
            errors["transformer"] = f"{type(exc).__name__}: {exc}"

    if "embedding" in retrievers:
        built_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        (model_dir / META_FILE).write_text(
            json.dumps({**meta, "built_at": built_at, "schema_version": SCHEMA_VERSION}, indent=2) + "\n",
            encoding="utf-8")

    if log:
        log(f"Evaluating {', '.join(retrievers)} on {len(questions)} questions…")
    result = evaluate(retrievers, kb, questions, depth)

    descriptions = {
        "tfidf": ("TF-IDF (word + char n-gram)",
                  "Lexical: cosine over word (1-2) and character (2-4) n-gram TF-IDF vectors."),
        "embedding": ("Embedding + FAISS",
                      f"Dense: {encoder_name} bi-encoder, exact inner-product search in FAISS."),
        "transformer": ("Embedding + cross-encoder",
                        f"Top-{depth} embedding candidates reordered by {reranker_name}."),
    }
    methods = [{"method": name, "label": descriptions[name][0], "description": descriptions[name][1],
                **result["methods"][name]} for name in retrievers]
    metrics = {
        "schema_version": SCHEMA_VERSION,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "kb_sha256": kb_sha,
        "kb": {
            "num_entries": len(kb),
            "by_origin": dict(Counter(entry["origin"] for entry in kb)),
            "by_category": dict(Counter(entry["category"] for entry in kb)),
            "eval_questions": len(questions),
            "eval_by_type": dict(Counter(q["type"] for q in questions)),
        },
        "models": info,
        "methods": methods,
        "failures": result["failures"],
        "method_errors": errors,
        "warning": _warning(kb, len(questions)),
    }
    (model_dir / METRICS_FILE).write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return metrics


def format_summary(metrics: dict[str, Any]) -> str:
    kb = metrics["kb"]
    lines = [f"{kb['num_entries']} KB entries {kb['by_origin']}, {kb['eval_questions']} evaluation questions."]
    lines.append(f"{'method':<12}{'R@1':>7}{'R@3':>7}{'R@5':>7}{'MRR':>7}{'p50 ms':>9}{'p95 ms':>9}")
    for m in metrics["methods"]:
        lines.append(f"{m['method']:<12}{m['recall_at_1']:>7.3f}{m['recall_at_3']:>7.3f}{m['recall_at_5']:>7.3f}"
                     f"{m['mrr']:>7.3f}{m['latency']['p50_ms']:>9.1f}{m['latency']['p95_ms']:>9.1f}")
    for method, message in metrics["method_errors"].items():
        lines.append(f"Not built: {method}: {message}")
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

    parser = argparse.ArgumentParser(description="Build and evaluate the Kisan Sahayak retrieval index.")
    parser.add_argument("--docs-file", type=Path, default=DEFAULT_DOCS)
    parser.add_argument("--seed-file", type=Path, default=DEFAULT_SEED)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_EVAL)
    parser.add_argument("--kb-file", type=Path, default=DEFAULT_KB)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--encoder", default=DEFAULT_ENCODER, help="sentence encoder (HuggingFace id)")
    parser.add_argument("--reranker", default=DEFAULT_RERANKER, help="cross-encoder (HuggingFace id)")
    parser.add_argument("--lexical-only", action="store_true", help="build the TF-IDF method only")
    parser.add_argument("--depth", type=int, default=RERANK_DEPTH, help="candidates the reranker reorders")
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        metrics = build_retrieval(
            args.docs_file, args.seed_file, args.eval_file, args.kb_file, args.model_dir,
            encoder_name=args.encoder, reranker_name=args.reranker, dense=not args.lexical_only,
            depth=args.depth, log=print,
        )
    except BuildError as exc:
        print(f"Failed: {exc}", file=sys.stderr)
        return 1
    print(format_summary(metrics))
    print(f"Models: {args.model_dir}")
    return 0
