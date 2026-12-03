"""Retrieval metrics: Recall@k, MRR and latency over a set of questions with gold answer ids.

A question has one or more acceptable gold ids (the same fact can appear in an advisory and in a Q&A
entry), and its rank is the position of the first gold id in the result list. Recall@k is therefore
"was any acceptable answer in the top k", which with one acceptable answer equals hit rate.
"""
from __future__ import annotations

import math
import time
from typing import Any, Mapping, Optional, Sequence

from app.nlp.retrieval import Retriever

KS = (1, 3, 5)
MAX_FAILURES = 12


def first_gold_rank(ranked_ids: Sequence[str], gold: set[str]) -> Optional[int]:
    for position, entry_id in enumerate(ranked_ids, start=1):
        if entry_id in gold:
            return position
    return None


def aggregate(ranks: Sequence[Optional[int]]) -> dict[str, Any]:
    n = len(ranks)
    result: dict[str, Any] = {"n": n}
    for k in KS:
        result[f"recall_at_{k}"] = round(sum(1 for r in ranks if r is not None and r <= k) / n, 4) if n else 0.0
    result["mrr"] = round(sum(1 / r for r in ranks if r) / n, 4) if n else 0.0
    return result


def percentile(values: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile (q in 0-100) without needing numpy."""
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * q / 100
    low, high = math.floor(position), math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def latency_stats(values: Sequence[float]) -> dict[str, float]:
    return {
        "mean_ms": round(sum(values) / len(values), 2) if values else 0.0,
        "p50_ms": round(percentile(values, 50), 2),
        "p95_ms": round(percentile(values, 95), 2),
    }


def _timed_search(retriever: Retriever, query: str, depth: int) -> tuple[list[tuple[int, float]], float]:
    started = time.perf_counter()
    found = retriever.search(query, depth)
    return found, (time.perf_counter() - started) * 1000


def evaluate(
    retrievers: Mapping[str, Retriever],
    kb: Sequence[dict[str, Any]],
    questions: Sequence[dict[str, Any]],
    depth: int = 10,
) -> dict[str, Any]:
    """Run every question through every retriever and return per-method metrics plus failure cases."""
    ids = [entry["id"] for entry in kb]
    ranks: dict[str, list[Optional[int]]] = {name: [] for name in retrievers}
    latencies: dict[str, list[float]] = {name: [] for name in retrievers}
    ranked: dict[str, list[list[tuple[int, float]]]] = {name: [] for name in retrievers}

    for name, retriever in retrievers.items():
        # The first call pays one-off costs (lazy initialisation, memory allocation) that are not search latency.
        retriever.search(questions[0]["query"], depth)
        for question in questions:
            found, elapsed = _timed_search(retriever, question["query"], depth)
            gold = set(question["gold_ids"])
            ranks[name].append(first_gold_rank([ids[row] for row, _ in found], gold))
            latencies[name].append(elapsed)
            ranked[name].append(found)

    methods = {}
    for name in retrievers:
        by_type = {}
        for kind in sorted({q["type"] for q in questions}):
            by_type[kind] = aggregate([r for r, q in zip(ranks[name], questions) if q["type"] == kind])
        methods[name] = {**aggregate(ranks[name]), "latency": latency_stats(latencies[name]), "by_type": by_type}

    return {"methods": methods, "failures": _failures(retrievers, kb, questions, ranks, ranked, depth)}


def _failures(
    retrievers: Mapping[str, Retriever],
    kb: Sequence[dict[str, Any]],
    questions: Sequence[dict[str, Any]],
    ranks: Mapping[str, Sequence[Optional[int]]],
    ranked: Mapping[str, Sequence[list[tuple[int, float]]]],
    depth: int,
) -> list[dict[str, Any]]:
    by_id = {entry["id"]: entry for entry in kb}
    scored = []
    for index, question in enumerate(questions):
        # Not-retrieved counts as one past the depth so that it sorts as worse than any real rank.
        severity = sum((ranks[name][index] or depth + 1) - 1 for name in retrievers)
        if severity > 0:
            scored.append((severity, index))
    scored.sort(key=lambda item: (-item[0], item[1]))

    failures = []
    for _, index in scored[:MAX_FAILURES]:
        question = questions[index]
        gold = set(question["gold_ids"])
        failures.append({
            "id": question["id"], "query": question["query"], "type": question["type"],
            "gold": [{"id": g, "question": by_id[g]["question"], "answer": by_id[g]["answer"]}
                     for g in question["gold_ids"]],
            "outcomes": [
                {"method": name, "rank": ranks[name][index], "top": [
                    {"id": kb[row]["id"], "question": kb[row]["question"], "score": round(float(score), 4),
                     "is_gold": kb[row]["id"] in gold}
                    for row, score in ranked[name][index][:3]
                ]}
                for name in retrievers
            ],
        })
    return failures
