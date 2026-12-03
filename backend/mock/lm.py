"""Mock language models: toy n-grams fitted on the ten sample docs in mock/data.py.

The held-out table and loss curve are illustrative sample values. The mock
"lstm" answers with the toy 4-gram so the page can be explored without PyTorch.
"""
import math

from app.nlp.hindi_text import normalize, split_sentences
from app.nlp.lm import generate_with, score_with, score_text, summarize_scores
from app.nlp.ngram import NGramLM, build_vocab, lm_tokens
from app.schemas.lm import (
    GenerateRequest,
    GenerateResponse,
    LMCorpusInfo,
    LossPoint,
    ModelEvaluation,
    PerplexityRequest,
    PerplexityResponse,
    ScoreRequest,
    ScoreResponse,
)
from mock.data import DOCS

_SENTENCES = [tokens for doc in DOCS for s in split_sentences(doc["text"]) if (tokens := lm_tokens(s))]
_VOCAB = build_vocab(_SENTENCES, min_count=1)
_MODELS = {
    name: NGramLM(order, _VOCAB).fit(_SENTENCES)
    for name, order in (("unigram", 1), ("bigram", 2), ("trigram", 3), ("fourgram", 4))
}
_MODELS["lstm"] = _MODELS["fourgram"]

_EVALUATION = [
    ModelEvaluation(model="unigram", kind="ngram", order=1, smoothing="add-k (k=0.1)",
                    train_perplexity=212.4, val_perplexity=268.9, test_perplexity=274.1, num_ngrams=1840),
    ModelEvaluation(model="bigram", kind="ngram", order=2, smoothing="interpolated Kneser-Ney (D=0.75)",
                    train_perplexity=38.2, val_perplexity=141.7, test_perplexity=146.3, num_ngrams=9120),
    ModelEvaluation(model="trigram", kind="ngram", order=3, smoothing="interpolated Kneser-Ney (D=0.75)",
                    train_perplexity=9.6, val_perplexity=128.4, test_perplexity=133.0, num_ngrams=21560),
    ModelEvaluation(model="fourgram", kind="ngram", order=4, smoothing="interpolated Kneser-Ney (D=0.75)",
                    train_perplexity=4.1, val_perplexity=131.2, test_perplexity=136.8, num_ngrams=33010),
    ModelEvaluation(model="lstm", kind="neural", smoothing="LSTM 1x128, emb 64, dropout 0.3",
                    train_perplexity=61.5, val_perplexity=118.9, test_perplexity=121.7, num_params=612_000),
]
_CURVE = [
    LossPoint(epoch=e, train_loss=round(t, 4), val_loss=round(v, 4), val_perplexity=round(math.exp(v), 3))
    for e in range(1, 21)
    for t, v in [(6.9 * math.exp(-e / 7) + 3.9, 6.6 * math.exp(-e / 5) + 4.75 + max(0, e - 14) * 0.02)]
]
_CORPUS = LMCorpusInfo(
    num_sentences=17960, train_sentences=14368, val_sentences=1796, test_sentences=1796,
    train_tokens=250000, vocab_size=8420, test_oov_rate=0.041, small_corpus=False,
    warning="Sample values for the held-out table; next-word and scoring use toy models fitted on 10 sample docs.",
)


def perplexity(req: PerplexityRequest) -> PerplexityResponse:
    text = normalize(req.text) if req.text else None
    results = []
    if text:
        results = [summarize_scores(name, score_text(_MODELS[name], text)) for name in dict.fromkeys(req.models)]
    best = min(_CURVE, key=lambda point: point.val_loss).epoch
    return PerplexityResponse(
        text=text, results=results, evaluation=_EVALUATION, loss_curve=_CURVE,
        best_epoch=best, corpus=_CORPUS, mock=True,
    )


def generate(req: GenerateRequest) -> GenerateResponse:
    return generate_with(_MODELS[req.model], req, mock=True)


def score(req: ScoreRequest) -> ScoreResponse:
    return score_with(_MODELS[req.model], req, mock=True)
