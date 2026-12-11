"""Module 12: one evaluation report over every trained module.

The report is assembled from the artifacts each module already writes. Nothing
is re-trained and no model is scored again here, so the numbers match the
module pages exactly. A module whose artifact is missing is reported as missing
instead of failing the whole page: partial reports are the normal state while
the project is being built module by module.

Artifacts read:
    data/cleaned/stats.json                         corpus
    models/embeddings_meta.json (+ saved vectors)   embeddings
    models/lm/lm_meta.json                           language models
    models/ner/ner_metrics.json                      NER
    models/intent/intent_metrics.json                intent
    models/retrieval/retrieval_metrics.json          retrieval
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import HTTPException

from app.config import get_settings
from app.nlp import corpus as corpus_nlp
from app.nlp import intent as intent_nlp
from app.nlp import lm as lm_nlp
from app.nlp import ner as ner_nlp
from app.nlp import retrieval as retrieval_nlp
from app.nlp.hindi_text import normalize
from app.nlp.lexicons import word_category
from app.schemas.corpus import CorpusStatsRequest, CorpusStatsResponse
from app.schemas.evaluation import (
    ConfusionMatrix,
    CorpusReport,
    CountItem,
    EmbeddingCheck,
    EmbeddingModelInfo,
    EmbeddingNeighbour,
    EmbeddingProbe,
    EmbeddingReport,
    ErrorExample,
    EvalDataset,
    EvalMetric,
    EvaluationRequest,
    EvaluationResponse,
    Finding,
    IntentClassRow,
    IntentModelRow,
    IntentReport,
    Limitation,
    LMModelRow,
    LMReport,
    MicroScores,
    NerModelRow,
    NerReport,
    ReportModule,
    RetrievalMethodRow,
    RetrievalReport,
    RetrievalTypeRow,
)
from app.schemas.intent import IntentMetricsRequest
from app.schemas.lm import PerplexityRequest
from app.schemas.ner import NerMetricsRequest
from app.schemas.retrieval import RetrievalMetricsRequest

MODULE_ORDER = ("corpus", "embeddings", "lm", "ner", "intent", "retrieval")

MODULE_META = {
    "corpus": (
        "कॉर्पस", "Corpus",
        "Run `python -m scripts.corpus build` to create data/cleaned/stats.json.",
        "`python -m scripts.corpus build` चलाकर data/cleaned/stats.json बनाएँ।",
    ),
    "embeddings": (
        "एम्बेडिंग", "Embeddings",
        "Run `python -m scripts.embeddings` to train FastText and Word2Vec.",
        "FastText और Word2Vec के लिए `python -m scripts.embeddings` चलाएँ।",
    ),
    "lm": (
        "भाषा मॉडल", "Language models",
        "Run `python -m scripts.lm` to train the n-gram and LSTM models.",
        "n-gram और LSTM के लिए `python -m scripts.lm` चलाएँ।",
    ),
    "ner": (
        "NER", "NER",
        "Annotate sentences, then run `python -m scripts.ner train`.",
        "वाक्यों को annotate करके `python -m scripts.ner train` चलाएँ।",
    ),
    "intent": (
        "इरादा वर्गीकरण", "Intent classification",
        "Run `python -m scripts.intent` to train the intent classifiers.",
        "इरादा क्लासिफायर के लिए `python -m scripts.intent` चलाएँ।",
    ),
    "retrieval": (
        "रिट्रीवल", "Retrieval",
        "Run `python -m scripts.retrieval` to build the KB, index and metrics.",
        "KB, index और मेट्रिक्स के लिए `python -m scripts.retrieval` चलाएँ।",
    ),
}

_PROBE_WORDS = ("गेहूं", "टमाटर", "रतुआ", "झुलसा", "प्रोपिकोनाज़ोल", "यूरिया")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _settings():
    return get_settings()


def _rel(path: Path) -> str:
    """Repository-relative path for display; never leak an absolute local path."""
    root = Path(__file__).resolve().parents[3]
    try:
        return str(path.resolve().relative_to(root))
    except (OSError, ValueError):
        return path.name


def _detail(exc: HTTPException) -> tuple[str, str]:
    detail = exc.detail if isinstance(exc.detail, dict) else {}
    code = str(detail.get("code") or "EVALUATION_SOURCE_UNAVAILABLE")
    message = str(detail.get("message") or exc.detail or "The artifact could not be read.")
    return code, message


class MissingArtifact(RuntimeError):
    def __init__(self, code: str, message: str, path: Path):
        super().__init__(message)
        self.code = code
        self.message = message
        self.path = path


# --------------------------------------------------------------- report builders


def corpus_report(stats: CorpusStatsResponse, *, source: Optional[str] = None) -> CorpusReport:
    top = [CountItem(item=item.item, count=item.count) for item in stats.top_tokens[:10]]
    return CorpusReport(
        status="ok",
        source=source,
        generated_at=stats.generated_at,
        num_docs=stats.num_docs,
        num_sentences=stats.num_sentences,
        num_tokens=stats.num_tokens,
        vocab_size=stats.vocab_size,
        hapax_count=stats.hapax_count,
        type_token_ratio=stats.type_token_ratio,
        avg_doc_len_tokens=stats.avg_doc_len_tokens,
        avg_sentence_len_tokens=stats.avg_sentence_len_tokens,
        english_or_codemixed_pct=stats.english_or_codemixed_pct,
        numeric_token_pct=stats.numeric_token_pct,
        category_counts=stats.category_counts,
        source_counts=stats.source_counts,
        script_share=stats.token_script_share.model_dump(),
        top_terms=top,
    )


def lm_report(resp: Any) -> LMReport:
    models = [
        LMModelRow(
            model=row.model,
            kind=row.kind,
            order=row.order,
            smoothing=row.smoothing,
            train_perplexity=row.train_perplexity,
            val_perplexity=row.val_perplexity,
            test_perplexity=row.test_perplexity,
            num_ngrams=row.num_ngrams,
            num_params=row.num_params,
        )
        for row in resp.evaluation
    ]
    best = min(models, key=lambda row: row.test_perplexity) if models else None
    corpus = resp.corpus
    return LMReport(
        status="ok" if models else "missing",
        source=_rel(_settings().model_dir / "lm" / "lm_meta.json"),
        generated_at=corpus.trained_at if corpus else None,
        warning=corpus.warning if corpus else None,
        num_sentences=corpus.num_sentences if corpus else 0,
        train_sentences=corpus.train_sentences if corpus else 0,
        val_sentences=corpus.val_sentences if corpus else 0,
        test_sentences=corpus.test_sentences if corpus else 0,
        vocab_size=corpus.vocab_size if corpus else 0,
        test_oov_rate=corpus.test_oov_rate if corpus else 0.0,
        small_corpus=bool(corpus.small_corpus) if corpus else False,
        models=models,
        best_model=best.model if best else None,
        best_test_perplexity=best.test_perplexity if best else None,
        best_epoch=resp.best_epoch,
    )


def ner_report(resp: Any) -> NerReport:
    models = [
        NerModelRow(
            model=row.model,
            model_name=row.model_name,
            micro=MicroScores(**row.micro.model_dump()),
            macro_f1=row.macro_f1,
            token_accuracy=row.token_accuracy,
        )
        for row in resp.models
    ]
    best = max(models, key=lambda row: row.micro.f1) if models else None
    dataset = resp.dataset
    test_entities = sum(dataset.test_label_counts.values())
    return NerReport(
        status="partial" if resp.transformer_error else "ok",
        source=_rel(_settings().model_dir / "ner" / "ner_metrics.json"),
        generated_at=resp.trained_at,
        warning=resp.warning or resp.transformer_error,
        silver=resp.silver,
        num_sentences=dataset.num_sentences,
        train_sentences=dataset.train_sentences,
        test_sentences=dataset.test_sentences,
        num_entities=dataset.num_entities,
        test_entity_count=test_entities,
        label_counts=dataset.label_counts,
        models=models,
        best_model=best.model if best else None,
        best_f1=best.micro.f1 if best else None,
    )


def intent_report(resp: Any) -> IntentReport:
    models = [
        IntentModelRow(
            model=row.model,
            model_name=row.model_name,
            accuracy=row.accuracy,
            macro_f1=row.macro_f1,
            per_class=[IntentClassRow(**item.model_dump()) for item in row.per_class],
            confusion=row.confusion,
            accuracy_by_style=row.accuracy_by_style,
            cv_accuracy=row.cross_validation.accuracy_mean if row.cross_validation else None,
            cv_std=row.cross_validation.accuracy_std if row.cross_validation else None,
        )
        for row in resp.models
    ]
    best = max(models, key=lambda row: row.accuracy) if models else None
    dataset = resp.dataset
    return IntentReport(
        status="partial" if resp.transformer_error else "ok",
        source=_rel(_settings().model_dir / "intent" / "intent_metrics.json"),
        generated_at=resp.trained_at,
        warning=resp.warning or resp.transformer_error,
        num_examples=dataset.num_examples,
        train_examples=dataset.train_examples,
        test_examples=dataset.test_examples,
        label_counts=dataset.label_counts,
        style_counts=dataset.style_counts,
        models=models,
        best_model=best.model if best else None,
        best_accuracy=best.accuracy if best else None,
    )


def retrieval_report(resp: Any) -> RetrievalReport:
    methods = [
        RetrievalMethodRow(
            method=row.method,
            label=row.label,
            recall_at_1=row.recall_at_1,
            recall_at_3=row.recall_at_3,
            recall_at_5=row.recall_at_5,
            mrr=row.mrr,
            mean_ms=row.latency.mean_ms,
            p50_ms=row.latency.p50_ms,
            p95_ms=row.latency.p95_ms,
            by_type={
                key: RetrievalTypeRow(type=key, **value.model_dump())
                for key, value in row.by_type.items()
            },
        )
        for row in resp.methods
    ]
    best = max(methods, key=lambda row: row.mrr) if methods else None
    return RetrievalReport(
        status="partial" if resp.method_errors else "ok",
        source=_rel(_settings().model_dir / "retrieval" / "retrieval_metrics.json"),
        generated_at=resp.built_at,
        warning=resp.warning,
        num_entries=resp.kb.num_entries,
        by_origin=resp.kb.by_origin,
        by_category=resp.kb.by_category,
        eval_questions=resp.kb.eval_questions,
        eval_by_type=resp.kb.eval_by_type,
        encoder=resp.models.encoder,
        reranker=resp.models.reranker,
        index=resp.models.index,
        methods=methods,
        method_errors=resp.method_errors,
        best_method=best.method if best else None,
        best_mrr=best.mrr if best else None,
    )


def _embedding_report() -> EmbeddingReport:
    model_dir = _settings().model_dir
    meta_path = model_dir / "embeddings_meta.json"
    if not meta_path.exists():
        raise MissingArtifact(
            "EMBEDDINGS_NOT_BUILT",
            "Embedding metadata is missing. Run `python -m scripts.embeddings`.",
            meta_path,
        )
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MissingArtifact("EMBEDDINGS_INVALID", f"Could not read embeddings_meta.json: {exc}", meta_path) from exc

    source = _rel(meta_path)
    corpus = meta.get("corpus") if isinstance(meta.get("corpus"), dict) else {}
    raw_models = meta.get("models") if isinstance(meta.get("models"), dict) else {}
    models = [
        EmbeddingModelInfo(
            model=name,
            vocab_size=int((raw_models.get(name) or {}).get("vocab_size") or 0),
            dim=int((raw_models.get(name) or {}).get("dim") or 0),
        )
        for name in ("fasttext", "word2vec")
    ]
    checks = [
        EmbeddingCheck(
            key="metadata",
            label_hi="दोनों मॉडल और मेटाडेटा मौजूद",
            label_en="Both models and metadata are present",
            status="pass" if all(item.vocab_size > 0 for item in models) else "fail",
            detail_hi="FastText और Word2Vec की शब्दावली मिली।",
            detail_en="FastText and Word2Vec vocabularies were found.",
        )
    ]

    probes: list[EmbeddingProbe] = []
    probe_error: Optional[str] = None
    try:
        from app.nlp.embeddings import _bundle, _neighbors_for

        bundle = _bundle()
        for model in ("fasttext", "word2vec"):
            for word in _PROBE_WORDS:
                key = normalize(word).casefold()
                category = word_category(key)
                items, _, _ = _neighbors_for(bundle, model, key, 5)
                neighbours = [
                    EmbeddingNeighbour(word=item.word, category=item.category, score=item.score)
                    for item in items
                ]
                hits = sum(1 for item in neighbours if item.category == category)
                probes.append(
                    EmbeddingProbe(
                        model=model,
                        word=word,
                        category=category,
                        hit_rate=round(hits / len(neighbours), 4) if neighbours else 0.0,
                        neighbours=neighbours,
                    )
                )

        fasttext = bundle["fasttext"].wv
        word2vec = bundle["word2vec"].wv
        oov = "अज्ञातशब्द"
        fast_ok = oov not in fasttext.key_to_index and bool(
            _neighbors_for(bundle, "fasttext", oov, 1)[0]
        )
        word2vec_empty = not _neighbors_for(bundle, "word2vec", oov, 1)[0]
        checks.append(
            EmbeddingCheck(
                key="oov",
                label_hi="अज्ञात शब्द पर FastText का subword fallback",
                label_en="FastText subword fallback for an unknown word",
                status="pass" if fast_ok and word2vec_empty else "warn",
                detail_hi=(
                    "FastText ने अज्ञात शब्द के लिए neighbour दिए; Word2Vec ने नहीं (अपेक्षित)।"
                    if fast_ok and word2vec_empty
                    else "OOV व्यवहार अपेक्षित नहीं था; मॉडल फिर से जाँचें।"
                ),
                detail_en=(
                    "FastText returned neighbours for an OOV word; Word2Vec returned none (expected)."
                    if fast_ok and word2vec_empty
                    else "The OOV behaviour was not as expected; inspect the saved models."
                ),
            )
        )
    except Exception as exc:  # missing gensim, unreadable model, a bad vocabulary
        probe_error = f"{type(exc).__name__}: {exc}"
        checks.append(
            EmbeddingCheck(
                key="neighbour_probe",
                label_hi="neighbour शुद्धता जाँच",
                label_en="Neighbour sanity probe",
                status="skip",
                detail_hi="सेव किए गए वेक्टर लोड नहीं हो सके, इसलिए neighbour जाँच नहीं चली।",
                detail_en="The saved vectors could not be loaded, so the neighbour check did not run.",
            )
        )

    if probes:
        hit_rate = round(sum(item.hit_rate for item in probes) / len(probes), 4)
        status = "pass" if hit_rate >= 0.5 else "warn"
        checks.append(
            EmbeddingCheck(
                key="neighbour_purity",
                label_hi="श्रेणी-अनुरूप neighbour",
                label_en="Same-category neighbours",
                status=status,
                detail_hi=(
                    f"जाँच किए गए शब्दों के top-5 में औसतन {hit_rate:.0%} neighbour अपनी श्रेणी "
                    "का था (यादृच्छिक ≈25%)।"
                ),
                detail_en=(
                    f"On average {hit_rate:.0%} of top-5 neighbours shared the probe word's category "
                    "(random ≈25%)."
                ),
            )
        )
    else:
        hit_rate = None

    small = bool(corpus.get("small_corpus"))
    if small:
        checks.append(
            EmbeddingCheck(
                key="small_corpus",
                label_hi="छोटा प्रशिक्षण कॉर्पस",
                label_en="Small training corpus",
                status="warn",
                detail_hi=str(corpus.get("warning") or "कॉर्पस छोटा है; neighbours सांकेतिक हैं।"),
                detail_en=str(corpus.get("warning") or "The corpus is small; neighbours are illustrative."),
            )
        )

    return EmbeddingReport(
        status="partial" if probe_error else "ok",
        source=source,
        generated_at=meta.get("trained_at"),
        warning=corpus.get("warning") or probe_error,
        num_docs=int(corpus.get("num_docs") or 0),
        num_sentences=int(corpus.get("num_sentences") or 0),
        num_tokens=int(corpus.get("num_tokens") or 0),
        vocab_size=int(corpus.get("vocab_size") or 0),
        models=models,
        checks=checks,
        probes=probes,
        probe_hit_rate=hit_rate,
    )


# ------------------------------------------------------------------- narrative


def _pct(value: Optional[float], digits: int = 1) -> str:
    return "—" if value is None else f"{value * 100:.{digits}f}%"


def _num(value: Optional[float], digits: int = 0) -> str:
    if value is None:
        return "—"
    return f"{value:,.{digits}f}" if digits else f"{value:,.0f}"


def _one_error_points(n: int) -> Optional[float]:
    return 100.0 / n if n else None


def _model_corpus(report: Optional[CorpusReport], embeddings: Optional[EmbeddingReport]) -> Optional[tuple[int, int]]:
    """(docs, tokens) of the larger LM/embedding corpus (`make train-lm-big`), when it is larger than the tracked one."""
    if report and embeddings and embeddings.num_tokens > report.num_tokens:
        return embeddings.num_docs, embeddings.num_tokens
    return None


def _finding_corpus(report: Optional[CorpusReport], embeddings: Optional[EmbeddingReport] = None) -> Optional[Finding]:
    if not report or not report.num_tokens:
        return None
    bigger = _model_corpus(report, embeddings)
    bigger_en = (f" The language models and embeddings train on a larger corpus: {bigger[0]:,} documents / "
                 f"{bigger[1]:,} tokens (these samples plus Hindi Wikipedia farming articles)." if bigger else "")
    bigger_hi = (f" भाषा मॉडल और एम्बेडिंग एक बड़े कॉर्पस पर प्रशिक्षित हैं: {bigger[0]:,} दस्तावेज़ / "
                 f"{bigger[1]:,} टोकन (ये नमूने और हिंदी विकिपीडिया के कृषि लेख)।" if bigger else "")
    top_tokens = sum(item.count for item in report.top_terms)
    top_share = top_tokens / report.num_tokens if report.num_tokens else 0.0
    small = report.num_docs < 50 or report.num_tokens < 10_000
    tone = "warning" if small else "positive"
    return Finding(
        id="corpus-scale",
        tone=tone,
        title_hi=f"कॉर्पस का आकार: {report.num_docs} दस्तावेज़, {report.num_tokens:,} टोकन",
        title_en=f"Corpus scale: {report.num_docs} documents, {report.num_tokens:,} tokens",
        body_hi=(
            f"{report.num_sentences:,} वाक्यों में {report.vocab_size:,} शब्द-प्रकार हैं "
            f"(TTR {report.type_token_ratio:.2f}); शीर्ष 10 टोकन सभी टोकन का {top_share:.1%} हैं। "
            f"औसत वाक्य {report.avg_sentence_len_tokens:.1f} टोकन और code-mixed/English हिस्सा "
            f"{report.english_or_codemixed_pct:.1%} है। "
            + ("यह आकार सभी डाउनस्ट्रीम स्कोर की सबसे बड़ी सीमा है।" if small else "यह आगे के मॉडलों के लिए उपयोगी आधार है।")
            + bigger_hi
        ),
        body_en=(
            f"{report.num_sentences:,} sentences contain {report.vocab_size:,} word types "
            f"(TTR {report.type_token_ratio:.2f}); the top 10 tokens cover {top_share:.1%} of all tokens. "
            f"The average sentence is {report.avg_sentence_len_tokens:.1f} tokens and code-mixed/English text is "
            f"{report.english_or_codemixed_pct:.1%}. "
            + ("This size is the main ceiling on every downstream score." if small else "This is a usable base for the models.")
            + bigger_en
        ),
    )


def _finding_embeddings(report: Optional[EmbeddingReport]) -> Optional[Finding]:
    if not report or report.probe_hit_rate is None:
        return None
    rate = report.probe_hit_rate
    tone = "positive" if rate >= 0.5 else "warning"
    model = report.models[0].model if report.models else "FastText"
    return Finding(
        id="embedding-sanity",
        tone=tone,
        title_hi=f"एम्बेडिंग sanity: {_pct(rate)} neighbour अपनी श्रेणी के",
        title_en=f"Embedding sanity: {_pct(rate)} of neighbours share the probe category",
        body_hi=(
            f"{model} और Word2Vec पर {len(report.probes)} प्रोब चलाए गए; top-5 में same-category "
            f"neighbour का औसत {_pct(rate)} था (चार श्रेणियों में यादृच्छिक ≈25%)। "
            + ("वेक्टर अर्थपूर्ण दिखते हैं, पर छोटे कॉर्पस से श्रेणियाँ आंशिक रूप से शब्दकोश-आधारित हैं।"
               if tone == "positive" else "neighbour गुणवत्ता कमजोर है; अधिक साफ़ कॉर्पस या अलग आयाम जाँचें।")
        ),
        body_en=(
            f"{len(report.probes)} probes across {model} and Word2Vec averaged {_pct(rate)} same-category "
            f"neighbours in the top 5 (random across four categories ≈25%). "
            + ("The vectors look meaningful, although the small corpus and dictionary-based labels limit this check."
               if tone == "positive" else "Neighbour quality is weak; add cleaner text or review the vector size.")
        ),
    )


def _finding_lm(report: Optional[LMReport]) -> Optional[Finding]:
    if not report or not report.models or report.best_test_perplexity is None:
        return None
    unigram = next((row for row in report.models if row.model == "unigram"), None)
    best = min(report.models, key=lambda row: row.test_perplexity)
    gain = (
        (unigram.test_perplexity - best.test_perplexity) / unigram.test_perplexity
        if unigram and unigram.test_perplexity
        else None
    )
    tone = "warning" if report.small_corpus else "neutral"
    return Finding(
        id="lm-perplexity",
        tone=tone,
        title_hi=f"सर्वोत्तम held-out perplexity: {best.model} {best.test_perplexity:.1f}",
        title_en=f"Best held-out perplexity: {best.model} {best.test_perplexity:.1f}",
        body_hi=(
            f"पाँच में से {best.model} सबसे अच्छा test perplexity देता है"
            + (f" (unigram से {gain:.0%} कम)" if gain is not None else "")
            + f"; train {best.train_perplexity:.1f} बनाम test {best.test_perplexity:.1f} का अंतर ओवरफिटिंग दिखाता है। "
            f"Test OOV दर {report.test_oov_rate:.1%} है, इसलिए perplexity का हिस्सा `<unk>` से आता है।"
        ),
        body_en=(
            f"{best.model} gives the best test perplexity"
            + (f" ({gain:.0%} below the unigram)" if gain is not None else "")
            + f"; train {best.train_perplexity:.1f} versus test {best.test_perplexity:.1f} shows the overfitting gap. "
            f"The test OOV rate is {report.test_oov_rate:.1%}, so part of the perplexity comes from `<unk>`."
        ),
    )


def _finding_ner(report: Optional[NerReport]) -> Optional[Finding]:
    if not report or report.best_f1 is None:
        return None
    best = max(report.models, key=lambda row: row.micro.f1)
    others = [row for row in report.models if row.model != best.model]
    comparison = ""
    comparison_hi = ""
    if others:
        other = others[0]
        comparison = f" {other.model} scores {other.micro.f1:.3f}."
        comparison_hi = f" {other.model} का स्कोर {other.micro.f1:.3f} है।"
    tone = "critical" if report.silver else ("warning" if report.best_f1 < 0.7 else "positive")
    return Finding(
        id="ner-f1",
        tone=tone,
        title_hi=f"NER इकाई-स्तरीय F1: {report.best_f1:.3f} ({best.model})",
        title_en=f"NER entity-level F1: {report.best_f1:.3f} ({best.model})",
        body_hi=(
            f"यह {report.test_sentences} test वाक्यों और {report.test_entity_count} test इकाइयों पर है।"
            + comparison_hi
            + (" लेबल silver gazetteer से हैं और CRF भी वही gazetteer feature के रूप में देखता है, "
               "इसलिए यह स्कोर circular है — gold annotations के बिना इसे प्रदर्शन न मानें।"
               if report.silver else " परीक्षण सेट छोटा है; प्रति-लेबल स्कोर कुछ त्रुटियों से बहुत बदलते हैं।")
        ),
        body_en=(
            f"Measured on {report.test_sentences} test sentences and {report.test_entity_count} test entities."
            + comparison
            + (" The labels are silver gazetteer labels and the CRF also sees that gazetteer as a feature, "
               "so this score is circular — do not read it as model performance until gold annotations exist."
               if report.silver else " The test set is small; per-label scores move a lot with a few errors.")
        ),
    )


def _finding_intent(report: Optional[IntentReport]) -> Optional[Finding]:
    if not report or report.best_accuracy is None:
        return None
    best = max(report.models, key=lambda row: row.accuracy)
    baseline = next((row for row in report.models if row.model != best.model), None)
    gap = (best.accuracy - baseline.accuracy) * 100 if baseline else None
    weakest_style = min(best.accuracy_by_style.items(), key=lambda item: item[1]) if best.accuracy_by_style else None
    one = _one_error_points(report.test_examples)
    tone = "warning" if report.test_examples < 100 else "positive"
    return Finding(
        id="intent-accuracy",
        tone=tone,
        title_hi=f"इरादा सटीकता: {_pct(best.accuracy)} ({best.model})",
        title_en=f"Intent accuracy: {_pct(best.accuracy)} ({best.model})",
        body_hi=(
            f"{best.model} का macro-F1 {best.macro_f1:.3f} है"
            + (f" और यह {baseline.model} से {gap:+.1f} अंक आगे है" if baseline and gap is not None else "")
            + f". परीक्षण में केवल {report.test_examples} प्रश्न हैं, इसलिए एक त्रुटि लगभग {one:.1f} अंक बदलती है"
            + (f"; सबसे कमज़ोर शैली {weakest_style[0]} ({_pct(weakest_style[1])}) है।" if weakest_style else "।")
        ),
        body_en=(
            f"{best.model} reaches {best.macro_f1:.3f} macro-F1"
            + (f" and is {gap:+.1f} points ahead of {baseline.model}" if baseline and gap is not None else "")
            + f". The test set has only {report.test_examples} queries, so one error moves accuracy by about {one:.1f} points"
            + (f"; the weakest script style is {weakest_style[0]} ({_pct(weakest_style[1])})." if weakest_style else ".")
        ),
    )


def _finding_retrieval(report: Optional[RetrievalReport]) -> Optional[Finding]:
    if not report or not report.methods or report.best_mrr is None:
        return None
    best = max(report.methods, key=lambda row: row.mrr)
    tfidf = next((row for row in report.methods if row.method == "tfidf"), None)
    fastest = min(report.methods, key=lambda row: row.p50_ms)
    gap = (best.mrr - tfidf.mrr) * 100 if tfidf and tfidf.method != best.method else None
    weakest = None
    if best.by_type:
        weakest = min(best.by_type.values(), key=lambda row: row.recall_at_1)
    one = _one_error_points(report.eval_questions)
    tone = "positive" if best.mrr >= 0.7 else "warning"
    speed = best.p50_ms / fastest.p50_ms if fastest.p50_ms else None
    return Finding(
        id="retrieval-quality",
        tone=tone,
        title_hi=f"सर्वोत्तम रिट्रीवल MRR: {best.mrr:.3f} ({best.method})",
        title_en=f"Best retrieval MRR: {best.mrr:.3f} ({best.method})",
        body_hi=(
            f"Recall@1 {best.recall_at_1:.3f}, Recall@5 {best.recall_at_5:.3f}"
            + (f"; TF-IDF से MRR {gap:+.1f} अंक" if gap is not None else "")
            + f". p50 लेटेंसी {best.p50_ms:.1f} ms"
            + (f" (सबसे तेज़ विधि का {speed:.1f}×)" if speed else "")
            + (f"; सबसे कमज़ोर प्रश्न-प्रकार {weakest.type} (Recall@1 {weakest.recall_at_1:.2f})" if weakest else "")
            + f". {report.eval_questions} प्रश्नों पर एक प्रश्न ≈{one:.1f} अंक है।"
        ),
        body_en=(
            f"Recall@1 {best.recall_at_1:.3f}, Recall@5 {best.recall_at_5:.3f}"
            + (f"; MRR is {gap:+.1f} points above TF-IDF" if gap is not None else "")
            + f". Median latency is {best.p50_ms:.1f} ms"
            + (f" ({speed:.1f}× the fastest method)" if speed else "")
            + (f"; the weakest question type is {weakest.type} (Recall@1 {weakest.recall_at_1:.2f})" if weakest else "")
            + f". With {report.eval_questions} questions, one question is about {one:.1f} points."
        ),
    )


def _finding_overall(
    modules: list[ReportModule], mock: bool, corpus: Optional[CorpusReport]
) -> Finding:
    available = sum(1 for module in modules if module.status != "missing")
    missing = [module.label_en for module in modules if module.status == "missing"]
    if mock:
        tone = "warning"
        title_en = f"Sample report: {available}/6 modules populated"
        title_hi = f"नमूना रिपोर्ट: {available}/6 मॉड्यूल भरे हैं"
        body_en = (
            "The figures on this page are mock values for UI review, not measurements. "
            "Switch evaluation (and the module you want to quote) to real mode before using any number."
        )
        body_hi = (
            "इस पेज की संख्याएँ UI जाँच के लिए mock हैं, माप नहीं। किसी भी आंकड़े को रिपोर्ट में "
            "लेने से पहले evaluation और संबंधित मॉड्यूल को real mode में चलाएँ।"
        )
    elif missing:
        tone = "warning"
        title_en = f"{available}/6 modules measured; {len(missing)} missing"
        title_hi = f"{available}/6 मॉड्यूल मापे गए; {len(missing)} अनुपलब्ध"
        body_en = "Missing: " + ", ".join(missing) + ". Missing modules are not failures of this page; their artifacts have not been built yet."
        body_hi = "अनुपलब्ध: " + ", ".join(missing) + "। ये पेज की विफलता नहीं हैं; इनके artifacts अभी बने नहीं हैं।"
    else:
        tone = "positive"
        title_en = "All six modules have measured artifacts"
        title_hi = "सभी छह मॉड्यूल के मापे गए artifacts मौजूद हैं"
        body_en = "The report is complete for this run. Rebuild a module and refresh to update its section; the files are read at request time."
        body_hi = "इस रन के लिए रिपोर्ट पूरी है। किसी मॉड्यूल को फिर से बनाकर refresh करें; फाइलें request के समय पढ़ी जाती हैं।"
    if corpus and corpus.num_docs < 50 and not mock:
        body_en += f" The corpus still has only {corpus.num_docs} documents."
        body_hi += f" कॉर्पस में अभी भी केवल {corpus.num_docs} दस्तावेज़ हैं।"
    return Finding(id="coverage", tone=tone, title_hi=title_hi, title_en=title_en, body_hi=body_hi, body_en=body_en)


def _limitations(
    *,
    mock: bool,
    corpus: Optional[CorpusReport],
    embeddings: Optional[EmbeddingReport],
    lm: Optional[LMReport],
    ner: Optional[NerReport],
    intent: Optional[IntentReport],
    retrieval: Optional[RetrievalReport],
    missing: list[str],
) -> list[Limitation]:
    small_parts_en: list[str] = []
    small_parts_hi: list[str] = []
    if corpus:
        small_parts_en.append(f"{corpus.num_docs} documents / {corpus.num_tokens:,} tokens")
        small_parts_hi.append(f"{corpus.num_docs} दस्तावेज़ / {corpus.num_tokens:,} टोकन")
    if intent:
        one = _one_error_points(intent.test_examples)
        small_parts_en.append(f"{intent.test_examples} intent test queries (one error ≈ {one:.1f} points)" if one else f"{intent.test_examples} intent test queries")
        small_parts_hi.append(f"{intent.test_examples} इरादा test प्रश्न (एक त्रुटि ≈ {one:.1f} अंक)" if one else f"{intent.test_examples} इरादा test प्रश्न")
    if ner:
        small_parts_en.append(f"{ner.test_sentences} NER test sentences / {ner.test_entity_count} entities")
        small_parts_hi.append(f"{ner.test_sentences} NER test वाक्य / {ner.test_entity_count} इकाइयाँ")
    if retrieval:
        one = _one_error_points(retrieval.eval_questions)
        small_parts_en.append(f"{retrieval.eval_questions} retrieval questions (one ≈ {one:.1f} points)" if one else f"{retrieval.eval_questions} retrieval questions")
        small_parts_hi.append(f"{retrieval.eval_questions} रिट्रीवल प्रश्न (एक ≈ {one:.1f} अंक)" if one else f"{retrieval.eval_questions} रिट्रीवल प्रश्न")
    if lm:
        small_parts_en.append(f"{lm.test_sentences} LM test sentences with {lm.test_oov_rate:.1%} OOV")
        small_parts_hi.append(f"{lm.test_sentences} LM test वाक्य, OOV {lm.test_oov_rate:.1%}")
    small_en = "; ".join(small_parts_en) or "The artifacts do not contain enough held-out data to estimate uncertainty."
    small_hi = "; ".join(small_parts_hi) or "artifacts में अनिश्चितता आँकने के लिए पर्याप्त held-out डेटा नहीं है।"

    style_note_en = ""
    style_note_hi = ""
    if intent and intent.models:
        best = max(intent.models, key=lambda row: row.accuracy)
        style = min(best.accuracy_by_style.items(), key=lambda item: item[1]) if best.accuracy_by_style else None
        if style:
            style_note_en = f" Accuracy varies by script style in this set (weakest {style[0]} {_pct(style[1])})."
            style_note_hi = f" इस सेट में लिपि-शैली के अनुसार सटीकता बदलती है (सबसे कमज़ोर {style[0]} {_pct(style[1])})।"

    measurement_bits_en: list[str] = []
    measurement_bits_hi: list[str] = []
    if mock:
        measurement_bits_en.append("Mock numbers are illustrative and are not measurements of a trained model.")
        measurement_bits_hi.append("Mock संख्याएँ केवल उदाहरण हैं, प्रशिक्षित मॉडल के माप नहीं।")
    if ner and ner.silver:
        measurement_bits_en.append("NER labels are silver gazetteer labels; the CRF also uses the gazetteer as a feature, so its score is circular.")
        measurement_bits_hi.append("NER लेबल silver gazetteer से हैं और CRF भी gazetteer को feature बनाता है, इसलिए स्कोर circular है।")
    if missing:
        measurement_bits_en.append(f"{len(missing)} module(s) had no artifact: {', '.join(missing)}.")
        measurement_bits_hi.append(f"{len(missing)} मॉड्यूल के artifacts नहीं मिले: {', '.join(missing)}।")
    warnings = [report.warning for report in (embeddings, lm, ner, intent, retrieval) if report and report.warning]
    if warnings:
        measurement_bits_en.append("The module pages also carry warnings: " + " ".join(str(item) for item in warnings[:3]))
        measurement_bits_hi.append("मॉड्यूल पेजों पर भी चेतावनियाँ हैं: " + " ".join(str(item) for item in warnings[:3]))
    if not measurement_bits_en:
        measurement_bits_en.append("All modules report measured artifacts; the remaining uncertainty is sample size, not missing data.")
        measurement_bits_hi.append("सभी मॉड्यूल के मापे गए artifacts हैं; बची अनिश्चितता नमूने के आकार की है, डेटा की कमी नहीं।")

    return [
        Limitation(
            key="wrong-advice",
            category="wrong_advice",
            severity="high",
            title_hi="गलत सलाह का जोखिम",
            title_en="Wrong-advice risk",
            body_hi=(
                "यह सलाहकार prototype है, निर्णय प्रणाली नहीं। गलत retrieval या गलत इरादा मिलने पर "
                "जवाब व्याकरणically सही पर कृषि-विज्ञान में गलत हो सकता है। कीटनाशक मात्रा, फसल अवस्था, "
                "प्रतीक्षा अवधि और सुरक्षा उपकरण सबसे संवेदनशील हैं। जवाब में जोड़ा गया safety नोट विशेषज्ञ "
                "जाँच की जगह नहीं ले सकता; किसान को KVK/ICAR से सत्यापित करने और खुद लागू न करने की सलाह दें।"
            ),
            body_en=(
                "This is an advisory prototype, not a decision system. A wrong retrieval or intent can produce "
                "a fluent answer that is agronomically wrong. Pesticide dose, crop stage, waiting period and "
                "protective equipment are the highest-risk parts. The appended safety note does not replace expert "
                "review; ask farmers to verify with a KVK/ICAR and never apply a dose from the bot unsupervised."
            ),
        ),
        Limitation(
            key="data-bias",
            category="data_bias",
            severity="high",
            title_hi="डेटा पूर्वाग्रह और लीकेज",
            title_en="Data bias and leakage",
            body_hi=(
                "रिट्रीवल seed उत्तर और मूल्यांकन प्रश्न परियोजना टीम ने ही लिखे हैं, इसलिए शब्द-मेल वाले "
                "प्रश्न आसान हो सकते हैं और TF-IDF का स्कोर बढ़ा-चढ़ा दिख सकता है। NER के silver लेबल और "
                "intent की hand-written queries असली किसान-भाषा का प्रतिनिधित्व नहीं करते। स्रोत, फसलें और "
                "Hinglish coverage असंतुलित हैं, इसलिए अलग बोली/क्षेत्र पर प्रदर्शन गिर सकता है।"
                + style_note_hi
            ),
            body_en=(
                "The retrieval seed answers and evaluation questions were written by the project team, so lexical "
                "overlap can make questions easier and inflate TF-IDF. Silver NER labels and hand-written intent "
                "queries do not represent real farmer language. Sources, crops and Hinglish coverage are uneven, "
                "so performance can drop on another dialect or region."
                + style_note_en
            ),
        ),
        Limitation(
            key="small-data",
            category="small_data",
            severity="high",
            title_hi="छोटा डेटा, कमज़ोर अनिश्चितता",
            title_en="Small data and wide uncertainty",
            body_hi=(
                f"रिपोर्ट जिन नमूनों पर टिकी है: {small_hi}। इन आकारों पर एक-दो उदाहरण पूरे निष्कर्ष बदल "
                "सकते हैं; confidence intervals रिपोर्ट नहीं किए गए हैं। बड़े कॉर्पस, अधिक gold annotations "
                "और अलग-अलग जनसांख्यिकी पर परीक्षण से पहले इन संख्याओं को उत्पादन सटीकता न मानें।"
            ),
            body_en=(
                f"The report rests on: {small_en}. At these sizes one or two examples can change a conclusion; "
                "confidence intervals are not reported. Do not treat these figures as production accuracy until "
                "the corpus, gold annotations and demographic coverage grow."
            ),
        ),
        Limitation(
            key="measurement",
            category="measurement",
            severity="medium",
            title_hi="मापन की सीमाएँ",
            title_en="Measurement caveats",
            body_hi=" ".join(measurement_bits_hi),
            body_en=" ".join(measurement_bits_en),
        ),
        Limitation(
            key="coverage",
            category="coverage",
            severity="medium",
            title_hi="कवरेज और ताज़गी",
            title_en="Coverage and freshness",
            body_hi=(
                "ज्ञान-आधार सीमित advisories, KCC-शैली पंक्तियों और हस्तलिखित seed से बना है; योजना की राशि, "
                "हेल्पलाइन और लिंक सार्वजनिक विवरण से लिखे गए हैं और बदल सकते हैं। मंडी भाव live नहीं मिले तो "
                "cache या sample दिखाते हैं; sample भाव असली बाज़ार नहीं हैं। उपयोग से पहले आधिकारिक पोर्टल देखें।"
            ),
            body_en=(
                "The knowledge base is limited to a few advisories, KCC-style rows and a hand-written seed. Scheme "
                "amounts, helplines and links were written from public descriptions and can change. Mandi prices "
                "fall back to cache or sample data; sample prices are not a real market. Check official portals "
                "before relying on any figures."
            ),
        ),
        Limitation(
            key="privacy",
            category="privacy",
            severity="low",
            title_hi="आवाज़ और निजता",
            title_en="Voice and privacy",
            body_hi=(
                "ब्राउज़र की voice input Chrome में Google के speech service का उपयोग करती है; ऑडियो डिवाइस से "
                "बाहर जाता है। चैट में नाम, फोन नंबर या खेत का पता न डालें। इस prototype में लॉगिन, उपयोगकर्ता "
                "सहमति प्रवाह या डेटा retention नीति नहीं है, इसलिए इसे सार्वजनिक सेवा के रूप में तैनात न करें।"
            ),
            body_en=(
                "Browser voice input uses Chrome's speech service, so audio leaves the device. Do not enter names, "
                "phone numbers or farm addresses in chat. This prototype has no login, consent flow or retention "
                "policy, so it should not be deployed as a public service without those safeguards."
            ),
        ),
    ]


def _datasets(
    corpus: Optional[CorpusReport],
    lm: Optional[LMReport],
    ner: Optional[NerReport],
    intent: Optional[IntentReport],
    retrieval: Optional[RetrievalReport],
) -> list[EvalDataset]:
    items: list[EvalDataset] = []
    if corpus:
        items.append(EvalDataset(key="corpus_docs", label_hi="कॉर्पस दस्तावेज़", label_en="Corpus documents", num_examples=corpus.num_docs))
    if corpus:
        items.append(EvalDataset(key="corpus_sentences", label_hi="कॉर्पस वाक्य", label_en="Corpus sentences", num_examples=corpus.num_sentences))
    if lm:
        items.append(EvalDataset(key="lm_test", label_hi="LM परीक्षण वाक्य", label_en="LM test sentences", num_examples=lm.test_sentences))
    if ner:
        items.append(EvalDataset(key="ner_test", label_hi="NER परीक्षण वाक्य", label_en="NER test sentences", num_examples=ner.test_sentences))
    if intent:
        items.append(EvalDataset(key="intent_test", label_hi="इरादा परीक्षण प्रश्न", label_en="Intent test queries", num_examples=intent.test_examples))
    if retrieval:
        items.append(EvalDataset(key="retrieval_eval", label_hi="रिट्रीवल प्रश्न", label_en="Retrieval questions", num_examples=retrieval.eval_questions))
    return items


def _metrics(
    corpus: Optional[CorpusReport],
    embeddings: Optional[EmbeddingReport],
    lm: Optional[LMReport],
    ner: Optional[NerReport],
    intent: Optional[IntentReport],
    retrieval: Optional[RetrievalReport],
) -> list[EvalMetric]:
    metrics: list[EvalMetric] = []
    if corpus:
        metrics.append(EvalMetric(
            task="corpus", name_hi="शब्दावली", name_en="Vocabulary", value=float(corpus.vocab_size),
            unit="count", note_hi="कॉर्पस में भिन्न शब्द-प्रकार।", note_en="Distinct word types in the corpus.",
        ))
        metrics.append(EvalMetric(
            task="corpus", name_hi="प्रकार-टोकन अनुपात", name_en="Type-token ratio", value=corpus.type_token_ratio,
            unit="ratio", note_hi="शब्दावली विविधता; ज़्यादा ऊँचा होना अपने आप अच्छा नहीं।",
            note_en="Vocabulary diversity; higher is not automatically better.",
        ))
    if embeddings and embeddings.probe_hit_rate is not None:
        metrics.append(EvalMetric(
            task="embeddings", name_hi="श्रेणी-अनुरूप neighbour", name_en="Category neighbour hit rate",
            value=embeddings.probe_hit_rate, baseline=0.25, unit="ratio",
            note_hi="top-5 में same-category neighbour का औसत हिस्सा; चार श्रेणियों पर यादृच्छिक ≈25%।",
            note_en="Average share of same-category top-5 neighbours; random across four categories ≈25%.",
        ))
    if lm and lm.best_test_perplexity is not None:
        unigram = next((row for row in lm.models if row.model == "unigram"), None)
        metrics.append(EvalMetric(
            task="lm", name_hi="सर्वोत्तम test perplexity", name_en="Best test perplexity",
            value=lm.best_test_perplexity, baseline=unigram.test_perplexity if unigram else None,
            unit="ppl", higher_is_better=False,
            note_hi=f"{lm.best_model} सबसे कम held-out perplexity; कम बेहतर।",
            note_en=f"{lm.best_model} has the lowest held-out perplexity; lower is better.",
        ))
    if ner and ner.best_f1 is not None:
        best = max(ner.models, key=lambda row: row.micro.f1)
        other = next((row for row in ner.models if row.model != best.model), None)
        metrics.append(EvalMetric(
            task="ner", name_hi="सर्वोत्तम इकाई-स्तरीय F1", name_en="Best entity-level F1",
            value=ner.best_f1, baseline=other.micro.f1 if other else None, unit="ratio",
            note_hi=f"{best.model} का micro F1; सख्त boundary + label मिलान।",
            note_en=f"{best.model} micro F1; strict boundary + label match.",
        ))
    if intent and intent.best_accuracy is not None:
        best = max(intent.models, key=lambda row: row.accuracy)
        other = next((row for row in intent.models if row.model != best.model), None)
        metrics.append(EvalMetric(
            task="intent", name_hi="सर्वोत्तम सटीकता", name_en="Best accuracy",
            value=best.accuracy, baseline=other.accuracy if other else None, unit="ratio",
            note_hi=f"{best.model} की test सटीकता; बेसलाइन दूसरा मॉडल है।",
            note_en=f"{best.model} test accuracy; the baseline is the other model.",
        ))
    if retrieval and retrieval.best_mrr is not None:
        best = max(retrieval.methods, key=lambda row: row.mrr)
        tfidf = next((row for row in retrieval.methods if row.method == "tfidf"), None)
        metrics.append(EvalMetric(
            task="retrieval", name_hi="सर्वोत्तम MRR", name_en="Best MRR",
            value=best.mrr, baseline=tfidf.mrr if tfidf and tfidf.method != best.method else None, unit="ratio",
            note_hi=f"{best.method} का MRR; बेसलाइन TF-IDF है।",
            note_en=f"{best.method} MRR; the baseline is TF-IDF.",
        ))
    return metrics


def _confusion(intent: Optional[IntentReport]) -> ConfusionMatrix:
    if intent and intent.models:
        best = max(intent.models, key=lambda row: row.accuracy)
        if best.confusion:
            return best.confusion
    return ConfusionMatrix(labels=[], matrix=[])


def _error_examples(
    include: bool,
    intent: Optional[IntentReport],
    retrieval: Optional[RetrievalReport],
) -> list[ErrorExample]:
    if not include:
        return []
    examples: list[ErrorExample] = []
    # The slim intent report intentionally omits the full misclassified list, so
    # read it from the metrics file when it is available. This keeps examples
    # consistent with the intent page without re-running the classifier.
    try:
        path = _settings().model_dir / "intent" / "intent_metrics.json"
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        models = payload.get("models") or {}
        if intent and intent.best_model:
            result = models.get(intent.best_model) or {}
            for row in (result.get("misclassified") or [])[:4]:
                examples.append(ErrorExample(
                    task="intent",
                    input=str(row.get("text", "")),
                    expected=str(row.get("expected", "")),
                    predicted=f"{row.get('predicted', '')} ({float(row.get('confidence') or 0):.2f})",
                    note_hi="गलत इरादा; आगे का रूट और जवाब दोनों बदल सकते हैं।",
                    note_en="Wrong intent; both the route and the answer can change.",
                ))
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        pass
    if retrieval:
        try:
            path = _settings().model_dir / "retrieval" / "retrieval_metrics.json"
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
            for row in (payload.get("failures") or [])[:4]:
                gold = (row.get("gold") or [{}])[0]
                outcome = next(
                    (item for item in row.get("outcomes") or [] if item.get("rank") != 1 and item.get("top")),
                    None,
                )
                top = (outcome or {}).get("top") or [{}]
                examples.append(ErrorExample(
                    task="retrieval",
                    input=str(row.get("query", "")),
                    expected=str(gold.get("question") or ""),
                    predicted=str(top[0].get("question") or "no result"),
                    note_hi=f"प्रकार {row.get('type', 'अज्ञात')}; कम से कम एक विधि पहली रैंक पर चूकी।",
                    note_en=f"Question type {row.get('type', 'unknown')}; at least one method missed rank 1.",
                ))
        except (OSError, json.JSONDecodeError, TypeError, ValueError, IndexError):
            pass
    return examples[:8]


def _summary(
    *,
    mock: bool,
    modules: list[ReportModule],
    corpus: Optional[CorpusReport],
    embeddings: Optional[EmbeddingReport],
    lm: Optional[LMReport],
    ner: Optional[NerReport],
    intent: Optional[IntentReport],
    retrieval: Optional[RetrievalReport],
) -> tuple[str, str]:
    available = sum(1 for module in modules if module.status != "missing")
    bits_en: list[str] = []
    bits_hi: list[str] = []
    if corpus and corpus.num_tokens:
        bits_en.append(f"corpus {corpus.num_docs:,} documents / {corpus.num_tokens:,} tokens")
        bits_hi.append(f"कॉर्पस {corpus.num_docs:,} दस्तावेज़ / {corpus.num_tokens:,} टोकन")
    if embeddings and embeddings.probe_hit_rate is not None:
        bits_en.append(f"embedding neighbour hit rate {_pct(embeddings.probe_hit_rate)}")
        bits_hi.append(f"एम्बेडिंग neighbour hit rate {_pct(embeddings.probe_hit_rate)}")
    if intent and intent.best_accuracy is not None:
        bits_en.append(f"intent accuracy {_pct(intent.best_accuracy)} ({intent.best_model})")
        bits_hi.append(f"इरादा सटीकता {_pct(intent.best_accuracy)} ({intent.best_model})")
    if ner and ner.best_f1 is not None:
        bits_en.append(f"NER entity F1 {ner.best_f1:.3f} ({ner.best_model})")
        bits_hi.append(f"NER इकाई F1 {ner.best_f1:.3f} ({ner.best_model})")
    if retrieval and retrieval.best_mrr is not None:
        bits_en.append(f"retrieval MRR {retrieval.best_mrr:.3f} ({retrieval.best_method})")
        bits_hi.append(f"रिट्रीवल MRR {retrieval.best_mrr:.3f} ({retrieval.best_method})")
    if lm and lm.best_test_perplexity is not None:
        bits_en.append(f"best test perplexity {lm.best_test_perplexity:.1f} ({lm.best_model})")
        bits_hi.append(f"सर्वोत्तम test perplexity {lm.best_test_perplexity:.1f} ({lm.best_model})")
    headline_en = "; ".join(bits_en) or "no module metrics are available"
    headline_hi = "; ".join(bits_hi) or "कोई मॉड्यूल मेट्रिक उपलब्ध नहीं है"
    if mock:
        return (
            f"नमूना मूल्यांकन रिपोर्ट ({available}/6 मॉड्यूल): {headline_hi}। ये संख्याएँ UI के लिए mock हैं, "
            "किसी प्रशिक्षित मॉडल का माप नहीं; किसी निष्कर्ष से पहले real artifacts बनाएँ।",
            f"Sample evaluation report ({available}/6 modules): {headline_en}. These are mock values for the UI, "
            "not measurements of a trained model; build the real artifacts before drawing conclusions.",
        )
    missing = [module.label_en for module in modules if module.status == "missing"]
    suffix_en = f" Missing artifacts: {', '.join(missing)}." if missing else " All six modules have artifacts."
    suffix_hi = f" अनुपलब्ध artifacts: {', '.join(missing)}।" if missing else " सभी छह मॉड्यूल के artifacts हैं।"
    small = corpus and (corpus.num_docs < 50 or corpus.num_tokens < 10_000)
    bigger = _model_corpus(corpus, embeddings)
    corpus_note_en = (
        f" The tracked corpus has only {corpus.num_docs} documents and {corpus.num_tokens:,} tokens, so the scores are "
        "pipeline checks rather than production accuracy." if small else ""
    ) + (f" Language models and embeddings use a larger {bigger[1]:,}-token corpus." if small and bigger else "")
    corpus_note_hi = (
        f" ट्रैक किए गए कॉर्पस में केवल {corpus.num_docs} दस्तावेज़ और {corpus.num_tokens:,} टोकन हैं, इसलिए ये स्कोर "
        "उत्पादन सटीकता नहीं, pipeline जाँच हैं।" if small else ""
    ) + (f" भाषा मॉडल और एम्बेडिंग {bigger[1]:,} टोकन के बड़े कॉर्पस का उपयोग करते हैं।" if small and bigger else "")
    return (
        f"मापी गई मूल्यांकन रिपोर्ट ({available}/6 मॉड्यूल): {headline_hi}।" + suffix_hi + corpus_note_hi,
        f"Measured evaluation report ({available}/6 modules): {headline_en}." + suffix_en + corpus_note_en,
    )


def assemble(
    *,
    generated_at: str,
    mock: bool,
    include_examples: bool,
    corpus: Optional[CorpusReport] = None,
    embeddings: Optional[EmbeddingReport] = None,
    lm: Optional[LMReport] = None,
    ner: Optional[NerReport] = None,
    intent: Optional[IntentReport] = None,
    retrieval: Optional[RetrievalReport] = None,
    module_errors: Optional[dict[str, str]] = None,
    error_examples: Optional[list[ErrorExample]] = None,
) -> EvaluationResponse:
    errors = module_errors or {}
    reports = {
        "corpus": corpus,
        "embeddings": embeddings,
        "lm": lm,
        "ner": ner,
        "intent": intent,
        "retrieval": retrieval,
    }
    modules: list[ReportModule] = []
    for key in MODULE_ORDER:
        label_hi, label_en, command_en, command_hi = MODULE_META[key]
        report = reports[key]
        status = report.status if report else "missing"
        note_en = None
        note_hi = None
        if status == "missing":
            note_en, note_hi = command_en, command_hi
        elif key in errors:
            note_en = note_hi = errors[key]
        modules.append(ReportModule(
            key=key, label_hi=label_hi, label_en=label_en, status=status,
            source=report.source if report else None,
            generated_at=report.generated_at if report else None,
            note_hi=note_hi, note_en=note_en,
        ))

    missing = [module.label_en for module in modules if module.status == "missing"]
    findings = [
        item for item in (
            _finding_overall(modules, mock, corpus),
            _finding_corpus(corpus, embeddings),
            _finding_embeddings(embeddings),
            _finding_lm(lm),
            _finding_ner(ner),
            _finding_intent(intent),
            _finding_retrieval(retrieval),
        ) if item is not None
    ]
    summary_hi, summary_en = _summary(
        mock=mock, modules=modules, corpus=corpus, embeddings=embeddings, lm=lm, ner=ner,
        intent=intent, retrieval=retrieval,
    )
    return EvaluationResponse(
        generated_at=generated_at,
        datasets=_datasets(corpus, lm, ner, intent, retrieval),
        metrics=_metrics(corpus, embeddings, lm, ner, intent, retrieval),
        confusion=_confusion(intent),
        error_examples=(
            error_examples if error_examples is not None
            else _error_examples(include_examples, intent, retrieval)
        ),
        summary_hi=summary_hi,
        summary_en=summary_en,
        mock=mock,
        modules=modules,
        available_modules=sum(1 for module in modules if module.status != "missing"),
        missing_modules=missing,
        module_errors=errors,
        corpus=corpus,
        embeddings=embeddings,
        lm=lm,
        ner=ner,
        intent=intent,
        retrieval=retrieval,
        findings=findings,
        limitations=_limitations(
            mock=mock, corpus=corpus, embeddings=embeddings, lm=lm, ner=ner, intent=intent,
            retrieval=retrieval, missing=missing,
        ),
    )


# ------------------------------------------------------------------- entry point


def build(req: EvaluationRequest) -> EvaluationResponse:
    """Read every module artifact and return one report. Missing artifacts are non-fatal."""
    errors: dict[str, str] = {}
    corpus = embeddings = lm = ner = intent = retrieval = None

    try:
        corpus = corpus_report(
            corpus_nlp.stats(CorpusStatsRequest(top_n=10)),
            source=_rel(_settings().data_dir / "cleaned" / "stats.json"),
        )
    except HTTPException as exc:
        code, message = _detail(exc)
        errors["corpus"] = f"{code}: {message}"
    except Exception as exc:  # malformed JSON with a valid envelope
        errors["corpus"] = f"{type(exc).__name__}: {exc}"

    try:
        embeddings = _embedding_report()
    except MissingArtifact as exc:
        errors["embeddings"] = f"{exc.code}: {exc.message}"
    except HTTPException as exc:
        code, message = _detail(exc)
        errors["embeddings"] = f"{code}: {message}"
    except Exception as exc:
        errors["embeddings"] = f"{type(exc).__name__}: {exc}"

    try:
        lm = lm_report(lm_nlp.perplexity(PerplexityRequest()))
    except HTTPException as exc:
        code, message = _detail(exc)
        errors["lm"] = f"{code}: {message}"
    except Exception as exc:
        errors["lm"] = f"{type(exc).__name__}: {exc}"

    try:
        ner = ner_report(ner_nlp.metrics(NerMetricsRequest()))
    except HTTPException as exc:
        code, message = _detail(exc)
        errors["ner"] = f"{code}: {message}"
    except Exception as exc:
        errors["ner"] = f"{type(exc).__name__}: {exc}"

    try:
        intent = intent_report(intent_nlp.metrics(IntentMetricsRequest()))
    except HTTPException as exc:
        code, message = _detail(exc)
        errors["intent"] = f"{code}: {message}"
    except Exception as exc:
        errors["intent"] = f"{type(exc).__name__}: {exc}"

    try:
        retrieval = retrieval_report(retrieval_nlp.metrics(RetrievalMetricsRequest()))
    except HTTPException as exc:
        code, message = _detail(exc)
        errors["retrieval"] = f"{code}: {message}"
    except Exception as exc:
        errors["retrieval"] = f"{type(exc).__name__}: {exc}"

    return assemble(
        generated_at=_now(),
        mock=False,
        include_examples=req.include_examples,
        corpus=corpus,
        embeddings=embeddings,
        lm=lm,
        ner=ner,
        intent=intent,
        retrieval=retrieval,
        module_errors=errors,
    )
