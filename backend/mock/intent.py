import math

from app.nlp.hindi_text import normalize
from app.schemas.intent import IntentRequest, IntentResponse
from mock.data import INTENT_KEYWORDS

LABELS = ["disease", "price", "scheme", "weather", "general"]
_TEMPERATURE = {"tfidf_lr": 1.0, "muril": 0.7}  # lower temperature = more confident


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
        text=normalize(req.text), model=req.model, intent=best,
        confidence=round(probs[best], 4),
        scores={k: round(v, 4) for k, v in probs.items()},
        matched_keywords=matched, mock=True,
    )
