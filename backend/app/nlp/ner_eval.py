"""NER evaluation: entity-level P/R/F1 and a token-level confusion matrix.

An entity counts as correct only when both its token boundaries and its label
match exactly (the CoNLL / seqeval convention). The confusion matrix collapses
B-/I- to the entity type and includes "O", so it shows both label confusions
and missed/spurious entities.
"""
from __future__ import annotations

from collections import Counter
from typing import Any, Sequence

from app.nlp.ner_data import ENTITY_LABELS, bio_entities


def _prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return round(precision, 4), round(recall, 4), round(f1, 4)


def evaluate(gold: Sequence[Sequence[str]], predicted: Sequence[Sequence[str]]) -> dict[str, Any]:
    tp: Counter = Counter()
    fp: Counter = Counter()
    fn: Counter = Counter()
    confusion_labels = ["O", *ENTITY_LABELS]
    index = {label: i for i, label in enumerate(confusion_labels)}
    matrix = [[0] * len(confusion_labels) for _ in confusion_labels]
    correct_tokens = total_tokens = 0

    for gold_tags, pred_tags in zip(gold, predicted):
        gold_set = set(bio_entities(gold_tags))
        pred_set = set(bio_entities(pred_tags))
        for entity in gold_set & pred_set:
            tp[entity[2]] += 1
        for entity in pred_set - gold_set:
            fp[entity[2]] += 1
        for entity in gold_set - pred_set:
            fn[entity[2]] += 1
        for g, p in zip(gold_tags, pred_tags):
            g_type = g[2:] if g != "O" else "O"
            p_type = p[2:] if p != "O" else "O"
            matrix[index.get(g_type, 0)][index.get(p_type, 0)] += 1
            correct_tokens += g == p
            total_tokens += 1

    per_label = []
    for label in ENTITY_LABELS:
        precision, recall, f1 = _prf(tp[label], fp[label], fn[label])
        per_label.append({
            "label": label, "precision": precision, "recall": recall, "f1": f1,
            "support": tp[label] + fn[label],
        })
    precision, recall, f1 = _prf(sum(tp.values()), sum(fp.values()), sum(fn.values()))
    supported = [row for row in per_label if row["support"]]
    macro_f1 = round(sum(row["f1"] for row in supported) / len(supported), 4) if supported else 0.0
    return {
        "micro": {"precision": precision, "recall": recall, "f1": f1},
        "macro_f1": macro_f1,
        "token_accuracy": round(correct_tokens / total_tokens, 4) if total_tokens else 0.0,
        "per_label": per_label,
        "confusion": {"labels": confusion_labels, "matrix": matrix},
    }
