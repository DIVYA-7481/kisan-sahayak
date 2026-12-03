import hashlib
import math

from app.nlp.hindi_text import HINDI_STOPWORDS, is_word_token, normalize, tokenize
from app.schemas.lm import LMResult, PerplexityRequest, PerplexityResponse, TokenScore

# Mean negative log-likelihood per token for each simulated model.
_MEAN_NLL = {"unigram": 7.1, "bigram": 5.7, "trigram": 5.2, "muril": 2.6, "indicbert": 3.0}
_METRIC = {"unigram": "perplexity", "bigram": "perplexity", "trigram": "perplexity",
           "muril": "pseudo_perplexity", "indicbert": "pseudo_perplexity"}


def _unit(token: str, model: str) -> float:
    digest = hashlib.md5(f"{model}|{token}".encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") / 2 ** 32


def _nll(token: str, model: str) -> float:
    nll = _MEAN_NLL[model] * (0.4 + 1.2 * _unit(token, model))
    if not is_word_token(token):
        return nll * 0.3
    if token.casefold() in HINDI_STOPWORDS:
        return nll * 0.5
    return nll


def perplexity(req: PerplexityRequest) -> PerplexityResponse:
    text = normalize(req.text)
    tokens = tokenize(text, normalize_first=False)
    if not tokens:
        raise ValueError("Text has no tokens after normalization.")
    results = []
    for model in dict.fromkeys(req.models):  # de-duplicate, keep order
        nlls = [_nll(t, model) for t in tokens]
        mean_nll = sum(nlls) / len(nlls)
        results.append(LMResult(
            model=model, metric=_METRIC[model],
            perplexity=round(math.exp(mean_nll), 2),
            avg_log_prob=round(-mean_nll, 4),
            num_tokens=len(tokens),
            token_scores=[TokenScore(token=t, log_prob=round(-n, 4)) for t, n in zip(tokens, nlls)],
        ))
    return PerplexityResponse(text=text, results=results, mock=True)
