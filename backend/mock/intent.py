import math

from app.nlp.hindi_text import normalize
from app.schemas.evaluation import ConfusionMatrix
from app.schemas.intent import (
    ClassMetric,
    IntentDatasetInfo,
    IntentMetricsRequest,
    IntentMetricsResponse,
    IntentModelMetrics,
    IntentRequest,
    IntentResponse,
    MisclassifiedExample,
)
from mock.data import INTENT_KEYWORDS

LABELS = ["disease", "price", "scheme", "weather", "general"]
_TEMPERATURE = {"tfidf_lr": 1.0, "muril": 0.7}  # lower temperature = more confident
_NAMES = {"tfidf_lr": "TF-IDF + LogisticRegression (नमूना)", "muril": "google/muril-base-cased (नमूना)"}


def classify(text: str, model: str = "tfidf_lr") -> tuple[str, dict[str, float], list[str]]:
    t = normalize(text).casefold()
    matched = {label: [k for k in INTENT_KEYWORDS.get(label, []) if k in t] for label in LABELS}
    logits = {label: 2.2 * len(matched[label]) for label in LABELS}
    logits["general"] += 0.8
    temp = _TEMPERATURE[model]
    exps = {k: math.exp(v / temp) for k, v in logits.items()}
    total = sum(exps.values())
    probs = {k: v / total for k, v in exps.items()}
    best = max(LABELS, key=lambda k: probs[k])
    return best, probs, matched[best]


def predict(req: IntentRequest) -> IntentResponse:
    best, probs, matched = classify(req.text, req.model)
    return IntentResponse(
        text=normalize(req.text), model=req.model, model_name=_NAMES[req.model], intent=best,
        confidence=round(probs[best], 4),
        scores={k: round(v, 4) for k, v in probs.items()},
        matched_keywords=matched, mock=True,
    )


# Rows are gold, columns predicted, in LABELS order; 8 test queries per intent.
_MATRICES = {
    "tfidf_lr": [[7, 0, 0, 0, 1], [0, 8, 0, 0, 0], [0, 0, 7, 0, 1], [0, 0, 0, 8, 0], [1, 0, 0, 0, 7]],
    "muril": [[8, 0, 0, 0, 0], [0, 8, 0, 0, 0], [0, 0, 8, 0, 0], [0, 0, 0, 7, 1], [0, 0, 0, 0, 8]],
}
_ERRORS = {
    "tfidf_lr": [
        ("fasal mein keede lag gaye hain kya karun", "disease", "general", 0.41, "hin"),
        ("किसान pension scheme में registration करना है", "scheme", "general", 0.38, "mix"),
        ("मिट्टी की जांच कहाँ होती है", "general", "disease", 0.36, "dev"),
    ],
    "muril": [("कल fog की warning है क्या", "weather", "general", 0.47, "mix")],
}


def _model_metrics(model: str) -> IntentModelMetrics:
    matrix = _MATRICES[model]
    rows = []
    for i, label in enumerate(LABELS):
        tp = matrix[i][i]
        predicted = sum(row[i] for row in matrix)
        support = sum(matrix[i])
        precision, recall = tp / predicted, tp / support
        f1 = 2 * precision * recall / (precision + recall)
        rows.append(ClassMetric(label=label, precision=round(precision, 4), recall=round(recall, 4),
                                f1=round(f1, 4), support=support))
    total = sum(map(sum, matrix))
    return IntentModelMetrics(
        model=model, model_name=_NAMES[model],
        accuracy=round(sum(matrix[i][i] for i in range(5)) / total, 4),
        macro_f1=round(sum(row.f1 for row in rows) / 5, 4),
        per_class=rows, confusion=ConfusionMatrix(labels=LABELS, matrix=matrix),
        misclassified=[MisclassifiedExample(text=t, expected=e, predicted=p, confidence=c, style=s)
                       for t, e, p, c, s in _ERRORS[model]],
        accuracy_by_style={"dev": 0.95, "hin": 0.89, "mix": 0.9},
    )


def metrics(req: IntentMetricsRequest) -> IntentMetricsResponse:
    counts = {label: 40 for label in LABELS}
    return IntentMetricsResponse(
        trained_at="2026-12-03T09:30:00+00:00",
        dataset=IntentDatasetInfo(
            num_examples=200, train_examples=160, test_examples=40, label_counts=counts,
            style_counts={"dev": 110, "hin": 45, "mix": 45}, test_label_counts={label: 8 for label in LABELS},
        ),
        models=[_model_metrics("tfidf_lr"), _model_metrics("muril")],
        warning="नमूना मेट्रिक्स (mock): ये किसी प्रशिक्षित मॉडल के माप नहीं हैं।",
        mock=True,
    )
