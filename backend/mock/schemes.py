from app.nlp.hindi_text import normalize
from app.schemas.schemes import Scheme, SchemesSearchRequest, SchemesSearchResponse
from mock.data import SCHEMES


def search(req: SchemesSearchRequest) -> SchemesSearchResponse:
    q = normalize(req.query).casefold()
    scored = []
    for s in SCHEMES:
        if req.category and s["category"] != req.category:
            continue
        hits = sum(1 for k in s["keywords"] if k in q)
        if hits:
            scored.append((min(0.98, 0.45 + 0.2 * hits), s))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    results = [
        Scheme(**{k: v for k, v in s.items() if k != "keywords"}, score=round(score, 4))
        for score, s in scored[: req.top_k]
    ]
    return SchemesSearchResponse(query=req.query, results=results, mock=True)
