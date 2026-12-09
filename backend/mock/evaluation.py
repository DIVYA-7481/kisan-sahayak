"""Mock evaluation report for the dashboard's final page.

The report is assembled with the same Module 12 formatting code as the real
endpoint, but every module section is filled from the module's own mock
responder. The numbers are illustrative sample values, not measurements.
"""
from datetime import date

from app.nlp.hindi_text import normalize
from app.nlp.lexicons import word_category
from app.schemas.corpus import CorpusStatsRequest
from app.schemas.embeddings import NeighborsRequest
from app.schemas.evaluation import (
    EmbeddingCheck,
    EmbeddingModelInfo,
    EmbeddingNeighbour,
    EmbeddingProbe,
    EmbeddingReport,
    ErrorExample,
    EvaluationRequest,
    EvaluationResponse,
)
from app.schemas.intent import IntentMetricsRequest
from app.schemas.lm import PerplexityRequest
from app.schemas.ner import NerMetricsRequest
from app.schemas.retrieval import RetrievalMetricsRequest
from app.nlp import evaluation_report
from mock import corpus as m_corpus
from mock import embeddings as m_embeddings
from mock import intent as m_intent
from mock import lm as m_lm
from mock import ner as m_ner
from mock import retrieval as m_retrieval

_PROBE_WORDS = ("गेहूं", "टमाटर", "रतुआ", "झुलसा", "प्रोपिकोनाज़ोल", "यूरिया")


def _embedding_report() -> EmbeddingReport:
    corpus = m_embeddings.MOCK_CORPUS
    probes: list[EmbeddingProbe] = []
    for model in ("fasttext", "word2vec"):
        for word in _PROBE_WORDS:
            category = word_category(normalize(word))
            result = m_embeddings.neighbors(NeighborsRequest(word=word, model=model, top_k=5))
            neighbours = [
                EmbeddingNeighbour(word=item.word, category=item.category, score=item.score)
                for item in result.neighbors
            ]
            hits = sum(1 for item in neighbours if item.category == category)
            probes.append(EmbeddingProbe(
                model=model,
                word=word,
                category=category,
                hit_rate=round(hits / len(neighbours), 4) if neighbours else 0.0,
                neighbours=neighbours,
            ))
    hit_rate = round(sum(item.hit_rate for item in probes) / len(probes), 4) if probes else None
    checks = [
        EmbeddingCheck(
            key="metadata",
            label_hi="दोनों मॉडल और मेटाडेटा मौजूद",
            label_en="Both models and metadata are present",
            status="pass",
            detail_hi="नमूना FastText और Word2Vec शब्दावली मिली।",
            detail_en="Sample FastText and Word2Vec vocabularies were found.",
        ),
        EmbeddingCheck(
            key="neighbour_purity",
            label_hi="श्रेणी-अनुरूप neighbour",
            label_en="Same-category neighbours",
            status="pass" if (hit_rate or 0) >= 0.5 else "warn",
            detail_hi=f"नमूना top-5 में औसतन {(hit_rate or 0):.0%} neighbour अपनी श्रेणी का था।",
            detail_en=f"On average {(hit_rate or 0):.0%} of sample top-5 neighbours shared the probe category.",
        ),
        EmbeddingCheck(
            key="sample",
            label_hi="नमूना शब्दावली",
            label_en="Sample vocabulary",
            status="warn",
            detail_hi="Mock mode hand-written sample vectors दिखाता है, प्रशिक्षित वेक्टर नहीं।",
            detail_en="Mock mode shows hand-written sample vectors, not trained vectors.",
        ),
    ]
    return EmbeddingReport(
        status="ok",
        source="mock/embeddings.py",
        generated_at="2026-12-03T09:30:00+00:00",
        warning="Sample embedding vocabulary for UI review; set USE_MOCK_EMBEDDINGS=false after training.",
        num_docs=corpus.num_docs,
        num_sentences=corpus.num_sentences,
        num_tokens=corpus.num_tokens,
        vocab_size=corpus.vocab_size,
        models=[
            EmbeddingModelInfo(model="fasttext", vocab_size=corpus.vocab_size, dim=100),
            EmbeddingModelInfo(model="word2vec", vocab_size=corpus.vocab_size, dim=100),
        ],
        checks=checks,
        probes=probes,
        probe_hit_rate=hit_rate,
    )


def _error_examples() -> list[ErrorExample]:
    intent = m_intent.metrics(IntentMetricsRequest())
    retrieval = m_retrieval.metrics(RetrievalMetricsRequest())
    examples: list[ErrorExample] = []
    if intent.models:
        best = max(intent.models, key=lambda row: row.accuracy)
        for row in best.misclassified[:3]:
            examples.append(ErrorExample(
                task="intent",
                input=row.text,
                expected=row.expected,
                predicted=f"{row.predicted} ({row.confidence:.2f})",
                note_hi="गलत इरादा; आगे का रूट और जवाब दोनों बदल सकते हैं।",
                note_en="Wrong intent; both the route and the answer can change.",
            ))
    for failure in retrieval.failures[:2]:
        gold = failure.gold[0] if failure.gold else None
        outcome = next(
            (item for item in failure.outcomes if item.rank != 1 and item.top),
            failure.outcomes[0] if failure.outcomes else None,
        )
        top = outcome.top[0] if outcome and outcome.top else None
        examples.append(ErrorExample(
            task="retrieval",
            input=failure.query,
            expected=gold.question if gold else "—",
            predicted=top.question if top else "no result",
            note_hi=f"प्रकार {failure.type}; कम से कम एक विधि पहली रैंक पर चूकी।",
            note_en=f"Question type {failure.type}; at least one method missed rank 1.",
        ))
    return examples[:8]


def summary(req: EvaluationRequest) -> EvaluationResponse:
    corpus = evaluation_report.corpus_report(
        m_corpus.stats(CorpusStatsRequest(top_n=10)), source="mock/corpus.py",
    )
    embeddings = _embedding_report()
    lm = evaluation_report.lm_report(m_lm.perplexity(PerplexityRequest()))
    ner = evaluation_report.ner_report(m_ner.metrics(NerMetricsRequest()))
    intent = evaluation_report.intent_report(m_intent.metrics(IntentMetricsRequest()))
    retrieval = evaluation_report.retrieval_report(m_retrieval.metrics(RetrievalMetricsRequest()))
    lm.source = "mock/lm.py"
    ner.source = "mock/ner.py"
    intent.source = "mock/intent.py"
    retrieval.source = "mock/retrieval.py"
    return evaluation_report.assemble(
        generated_at=f"{date.today().isoformat()}T09:30:00+00:00",
        mock=True,
        include_examples=req.include_examples,
        corpus=corpus,
        embeddings=embeddings,
        lm=lm,
        ner=ner,
        intent=intent,
        retrieval=retrieval,
        error_examples=_error_examples() if req.include_examples else [],
    )
