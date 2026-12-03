from app.nlp.gazetteer import dosage_spans
from app.nlp.hindi_text import normalize, tokenize, tokenize_with_spans
from app.nlp.ner_data import ENTITY_LABELS
from app.schemas.common import Entity
from app.schemas.evaluation import ConfusionMatrix
from app.schemas.ner import (
    EntityMetric,
    MicroScores,
    NerCompareRequest,
    NerCompareResponse,
    NerDatasetInfo,
    NerMetricsRequest,
    NerMetricsResponse,
    NerModelMetrics,
    NerModelOutput,
    NerRequest,
    NerResponse,
)
from mock.data import GAZETTEER


def _build() -> tuple[dict[tuple[str, ...], str], int]:
    phrases: dict[tuple[str, ...], str] = {}
    for label, entries in GAZETTEER.items():
        for entry in entries:
            phrases[tuple(t.casefold() for t in tokenize(entry))] = label
    return phrases, max(len(k) for k in phrases)


_PHRASES, _MAXLEN = _build()
_SCORE = {"crf": 0.93, "transformer": 0.97}
_NAMES = {"crf": "CRF (नमूना)", "transformer": "google/muril-base-cased (नमूना)"}


def _tag(text: str, model: str) -> tuple[list[str], list[str], list[Entity]]:
    spans = tokenize_with_spans(text)
    tokens = [t for t, _, _ in spans]
    lowered = [t.casefold() for t in tokens]
    tags = ["O"] * len(tokens)
    entities: list[Entity] = []

    def add(i: int, n: int, label: str) -> None:
        tags[i] = f"B-{label}"
        for k in range(i + 1, i + n):
            tags[k] = f"I-{label}"
        start, end = spans[i][1], spans[i + n - 1][2]
        entities.append(Entity(text=text[start:end], label=label, start=start, end=end, score=_SCORE[model]))

    dosage = {start: end for start, end, _ in dosage_spans(tokens)}
    i = 0
    while i < len(tokens):
        if i in dosage:
            add(i, dosage[i] - i, "DOSAGE")
            i = dosage[i]
            continue
        matched = 0
        for n in range(min(_MAXLEN, len(tokens) - i), 0, -1):  # longest phrase first
            label = _PHRASES.get(tuple(lowered[i:i + n]))
            # The sample "transformer" skips locations so the side-by-side view shows a disagreement.
            if label and not (model == "transformer" and label == "LOCATION"):
                add(i, n, label)
                matched = n
                break
        i += matched or 1
    return tokens, tags, entities


def predict(req: NerRequest) -> NerResponse:
    text = normalize(req.text)
    tokens, tags, entities = _tag(text, req.model)
    return NerResponse(text=text, model=req.model, model_name=_NAMES[req.model], tokens=tokens,
                       tags=tags, entities=entities, mock=True)


def compare(req: NerCompareRequest) -> NerCompareResponse:
    text = normalize(req.text)
    outputs = []
    tokens: list[str] = []
    for model in ("crf", "transformer"):
        tokens, tags, entities = _tag(text, model)
        outputs.append(NerModelOutput(model=model, model_name=_NAMES[model], available=True,
                                      tags=tags, entities=entities))
    same = sum(a == b for a, b in zip(outputs[0].tags, outputs[1].tags))
    return NerCompareResponse(text=text, tokens=tokens, outputs=outputs,
                              agreement=round(same / len(tokens), 4) if tokens else None, mock=True)


_SAMPLE = {
    "crf": [(0.91, 0.88, 64), (0.82, 0.74, 41), (0.68, 0.61, 23), (0.86, 0.83, 30),
            (0.79, 0.71, 21), (0.88, 0.85, 26), (0.93, 0.81, 16), (0.90, 0.92, 25)],
    "transformer": [(0.94, 0.93, 64), (0.86, 0.83, 41), (0.75, 0.70, 23), (0.89, 0.90, 30),
                    (0.84, 0.80, 21), (0.90, 0.88, 26), (0.95, 0.88, 16), (0.87, 0.90, 25)],
}


def _sample_metrics(model: str) -> NerModelMetrics:
    rows = []
    for label, (p, r, support) in zip(ENTITY_LABELS, _SAMPLE[model]):
        rows.append(EntityMetric(label=label, precision=p, recall=r, f1=round(2 * p * r / (p + r), 4), support=support))
    total = sum(row.support for row in rows)
    precision = round(sum(row.precision * row.support for row in rows) / total, 4)
    recall = round(sum(row.recall * row.support for row in rows) / total, 4)
    labels = ["O", *ENTITY_LABELS]
    matrix = []
    for i, gold in enumerate(labels):
        support = 2200 if gold == "O" else _SAMPLE[model][i - 1][2] * 2
        recall_i = 0.985 if gold == "O" else _SAMPLE[model][i - 1][1]
        row = [0] * len(labels)
        row[i] = round(support * recall_i)
        missed = support - row[i]
        row[0 if i else 1] += missed // 2 if i else missed
        if i:
            row[(i % len(ENTITY_LABELS)) + 1] += missed - missed // 2
        matrix.append(row)
    return NerModelMetrics(
        model=model, model_name=_NAMES[model],
        micro=MicroScores(precision=precision, recall=recall, f1=round(2 * precision * recall / (precision + recall), 4)),
        macro_f1=round(sum(row.f1 for row in rows) / len(rows), 4),
        token_accuracy=0.962 if model == "crf" else 0.971,
        per_label=rows, confusion=ConfusionMatrix(labels=labels, matrix=matrix),
    )


def metrics(req: NerMetricsRequest) -> NerMetricsResponse:
    counts = {label: s[2] * 5 for label, s in zip(ENTITY_LABELS, _SAMPLE["crf"])}
    return NerMetricsResponse(
        trained_at="2026-12-03T09:30:00+00:00",
        dataset=NerDatasetInfo(num_sentences=400, train_sentences=320, test_sentences=80,
                               num_entities=sum(counts.values()), label_counts=counts,
                               test_label_counts={label: s[2] for label, s in zip(ENTITY_LABELS, _SAMPLE["crf"])}),
        models=[_sample_metrics("crf"), _sample_metrics("transformer")],
        warning="Sample metrics for illustration, not measurements of a trained model.",
        mock=True,
    )
