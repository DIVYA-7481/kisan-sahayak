from app.nlp.hindi_text import normalize, tokenize, tokenize_with_spans
from app.schemas.common import Entity
from app.schemas.ner import NerRequest, NerResponse
from mock.data import GAZETTEER


def _build() -> tuple[dict[tuple[str, ...], str], int]:
    phrases: dict[tuple[str, ...], str] = {}
    for label, entries in GAZETTEER.items():
        for entry in entries:
            phrases[tuple(t.casefold() for t in tokenize(entry))] = label
    return phrases, max(len(k) for k in phrases)


_PHRASES, _MAXLEN = _build()
_SCORE = {"crf": 0.93, "muril": 0.97}


def predict(req: NerRequest) -> NerResponse:
    text = normalize(req.text)
    spans = tokenize_with_spans(text)
    tokens = [t for t, _, _ in spans]
    lowered = [t.casefold() for t in tokens]
    tags = ["O"] * len(tokens)
    entities: list[Entity] = []

    i = 0
    while i < len(tokens):
        matched = 0
        for n in range(min(_MAXLEN, len(tokens) - i), 0, -1):  # longest phrase first
            label = _PHRASES.get(tuple(lowered[i:i + n]))
            if label:
                tags[i] = f"B-{label}"
                for k in range(i + 1, i + n):
                    tags[k] = f"I-{label}"
                start, end = spans[i][1], spans[i + n - 1][2]
                entities.append(Entity(text=text[start:end], label=label, start=start, end=end,
                                       score=_SCORE[req.model]))
                matched = n
                break
        i += matched or 1

    return NerResponse(text=text, model=req.model, tokens=tokens, tags=tags, entities=entities, mock=True)
