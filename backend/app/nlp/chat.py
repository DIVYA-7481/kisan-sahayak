"""Chat orchestration: normalize -> intent -> NER -> route -> short Hindi answer -> safety note.

The chatbot trains nothing itself; it wires the other modules together and decides when to give up:

* disease / weather / general -> retrieval, then TextRank trims the best advisory to 3-4 lines
* price                        -> mandi service
* scheme                       -> scheme finder
* anything below ``CONFIDENCE_THRESHOLD`` -> the fixed "ask your KVK" fallback

Every stage degrades instead of failing: a missing model (503) lowers what the bot can do, it does not
turn the whole chat into an error.
"""
from __future__ import annotations

import math
import time
import uuid
from dataclasses import dataclass, field
from typing import Callable, Optional

from fastapi import HTTPException

from app.errors import ResourceNotFound
from app.nlp import intent, mandi, ner, retrieval, schemes, summarize
from app.nlp.gazetteer import suggest_spans
from app.nlp.hindi_text import is_word_token, normalize, split_sentences, tokenize, tokenize_with_spans
from app.schemas.chat import ChatRequest, ChatResponse, FollowUp, TraceStep
from app.schemas.common import Entity, SourceRef
from app.schemas.intent import IntentRequest
from app.schemas.mandi import MandiPriceRequest
from app.schemas.ner import NerRequest
from app.schemas.retrieval import RetrievalHit, RetrievalRequest
from app.schemas.schemes import SchemesSearchRequest
# Chosen on 13 probe queries (see PROJECT_STATE.md): in-scope questions scored 0.59-1.0, off-topic ones
# 0.05-0.20. Too few examples to call it calibrated; re-tune it when real chat logs exist.
CONFIDENCE_THRESHOLD = 0.5
SUMMARY_SENTENCES = 4
RETRIEVAL_TOP_K = 5
SHOWN_HITS = 3

FALLBACK_HI = "मुझे पक्का नहीं पता, कृपया अपने नजदीकी KVK से संपर्क करें।"
FALLBACK_HINT_HI = "आप फसल का नाम और समस्या थोड़ा विस्तार से बताकर फिर पूछ सकते हैं।"
# Forecast questions ("कल बारिश होगी?") have no answer in the advisory knowledge base, and this assistant has no
# live forecast feed, so instead of the generic fallback it says so and points to the official IMD services.
WEATHER_LINES_HI = [
    "मैं मौसम का ताज़ा पूर्वानुमान नहीं देता; गलत पूर्वानुमान से फसल को नुकसान हो सकता है।",
    "अपने ज़िले का 5 दिन का पूर्वानुमान और कृषि मौसम सलाह भारत मौसम विज्ञान विभाग (IMD) के 'मेघदूत' और "
    "'मौसम' ऐप या mausam.imd.gov.in पर मुफ्त देखें।",
    "बारिश की संभावना हो तो कीटनाशक का छिड़काव और सिंचाई टाल दें, और कटी फसल को ढककर रखें।",
]
WEATHER_SOURCE = SourceRef(name="भारत मौसम विज्ञान विभाग (IMD)", title="मौसम पूर्वानुमान और कृषि मौसम सलाह",
                           url="https://mausam.imd.gov.in/")
WEATHER_FOLLOW_UPS = [
    FollowUp(text="पाला पड़ने से फसल कैसे बचाएं?"),
    FollowUp(text="बारिश के बाद गेहूं में कौन से रोग लगते हैं?"),
]
DISCLAIMER_HI = (
    "सुरक्षा सूचना: किसी भी कीटनाशक या दवा की मात्रा प्रयोग से पहले अपने नजदीकी KVK या कृषि अधिकारी से "
    "अवश्य पुष्टि करें, और पैकेट पर लिखा लेबल पढ़ें।"
)
GREETING_LINES = [
    "नमस्ते! मैं किसान सहायक हूं।",
    "मैं फसल रोग, सरकारी योजनाओं और मंडी भाव में आपकी मदद कर सकता हूं।",
    "अपना सवाल हिंदी में लिखें या माइक से बोलें।",
]
_GREETING_WORDS = frozenset(normalize(w).casefold() for w in (
    "नमस्ते नमस्कार प्रणाम हेलो हैलो हेल्लो हाय धन्यवाद शुक्रिया थैंक्यू जी सर hello hi hey thanks thank you"
).split())
_TREND_HI = {"up": "बढ़ा", "down": "घटा", "stable": "लगभग स्थिर रहा"}
_DATA_NOTE_HI = {
    "sample": "ध्यान दें: यह नमूना डेटा है, असली मंडी भाव नहीं।",
    "cache": "ध्यान दें: यह पहले सहेजा गया डेटा है, आज का भाव अलग हो सकता है।",
}
_SCHEME_ASKS = {
    "PMKISAN": "पीएम-किसान योजना की जानकारी दीजिए",
    "PMFBY": "फसल बीमा योजना की जानकारी दीजिए",
    "KCC": "किसान क्रेडिट कार्ड कैसे बनवाएं?",
}
_STARTER_FOLLOW_UPS = [
    FollowUp(text="टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?"),
    FollowUp(text="गेहूं का मंडी भाव बताइए"),
    FollowUp(text="पीएम-किसान योजना की जानकारी दीजिए"),
]


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def _clip(x: float) -> float:
    return max(0.0, min(1.0, x))


# Retrieval scores are not on one scale, so each method gets its own map to a 0-1 "is this relevant" value.
# transformer: cross-encoder logit. embedding: cosine, which sits in a narrow 0.78-0.94 band.
# tfidf: cosine, where unrelated text tops out near 0.15.
_EVIDENCE: dict[str, Callable[[float], float]] = {
    "transformer": lambda score: _sigmoid(score / 2),
    "embedding": lambda score: _clip((score - 0.82) / 0.08),
    "tfidf": lambda score: _clip((score - 0.15) / 0.2),
}


@dataclass
class _Answer:
    lines: list[str]
    route: str
    confidence: float
    sources: list[SourceRef] = field(default_factory=list)
    retrieved: list[RetrievalHit] = field(default_factory=list)
    follow_ups: list[FollowUp] = field(default_factory=list)


def _step(trace: list[TraceStep], name: str, run: Callable[[], object], describe: Callable[[object], str]):
    started = time.perf_counter()
    result = run()
    trace.append(TraceStep(step=name, summary=describe(result),
                           latency_ms=round((time.perf_counter() - started) * 1000, 1)))
    return result


# --- understanding -------------------------------------------------------------------------------

def _is_greeting(text: str) -> bool:
    words = [t.casefold() for t in tokenize(text) if is_word_token(t)]
    return bool(words) and all(w in _GREETING_WORDS for w in words)


def _classify(text: str) -> tuple[str, float, str]:
    """Label from the stronger model; confidence is the lower of the two models' probability for that label.

    MuRIL is ~92% accurate but reports ~0.99+ even on nonsense, so its probability alone cannot gate a
    fallback. The TF-IDF model is weaker but honest about doubt; taking the minimum keeps both signals.
    """
    results = {}
    for model in ("muril", "tfidf_lr"):
        try:
            results[model] = intent.predict(IntentRequest(text=text, model=model))
        except HTTPException:  # not trained / dependency missing: carry on with the other one
            continue
    if not results:
        return "general", 0.0, "no intent model available"
    primary = results.get("muril") or results["tfidf_lr"]
    shares = {m: r.scores.get(primary.intent, 0.0) for m, r in results.items()}
    detail = ", ".join(f"{m} {p:.2f}" for m, p in shares.items())
    return primary.intent, min(shares.values()), f"{primary.intent} ({detail}; min used)"


def _entities(text: str) -> tuple[list[Entity], str]:
    try:
        return ner.predict(NerRequest(text=text, model="crf")).entities, "crf"
    except HTTPException:  # CRF not trained: gazetteer matches are a weaker but usable substitute
        spans = tokenize_with_spans(text)
        found = suggest_spans([t for t, _, _ in spans])
        return [Entity(text=text[spans[s][1]:spans[e - 1][2]], label=label,
                       start=spans[s][1], end=spans[e - 1][2], score=0.5) for s, e, label in found], "gazetteer"


def _crop_in(entities: list[Entity]) -> Optional[str]:
    return next((e.text for e in entities if e.label == "CROP"), None)


def _crop_from_history(req: ChatRequest) -> Optional[str]:
    for turn in reversed(req.history):
        if turn.role == "user":
            crop = _crop_in(_entities(normalize(turn.content))[0])
            if crop:
                return crop
    return None


# --- routes --------------------------------------------------------------------------------------

def _advisory_lines(top: RetrievalHit, query: str) -> tuple[list[str], str]:
    """Return (lines to show, the full advisory text).

    A long advisory is cut to ``SUMMARY_SENTENCES`` sentences by query-biased TextRank; a short Q&A
    answer is already the answer, so it is shown whole.
    """
    entries = retrieval.knowledge_base()
    entry = next((e for e in entries if e["id"] == top.doc_id), None)
    if entry and entry["origin"] == "advisory":
        passages = [e["answer"] for e in entries if e["doc_id"] == entry["doc_id"]]
    else:
        passages = [top.answer]
    sentences = list(dict.fromkeys(s for p in passages for s in split_sentences(p)))
    full = " ".join(sentences)
    if len(sentences) <= SUMMARY_SENTENCES:
        return sentences, full
    scores = summarize.score_sentences(sentences, "extractive", query)
    return [sentences[i] for i in summarize.pick(scores, SUMMARY_SENTENCES)], full


def _related_questions(hits: list[RetrievalHit], method: str, crop: Optional[str]) -> list[FollowUp]:
    """Other knowledge-base questions the retriever also found relevant.

    Suggesting questions the bot can demonstrably answer beats hand-written chips such as "what is the
    organic treatment?", which the knowledge base may have nothing on.
    """
    seen, chips = {hits[0].question}, []
    for hit in hits[1:]:
        relevant = _EVIDENCE[method](hit.score) >= CONFIDENCE_THRESHOLD
        same_crop = crop is None or hit.crop in (None, crop)
        if relevant and same_crop and hit.question not in seen:
            seen.add(hit.question)
            chips.append(FollowUp(text=hit.question))
        if len(chips) == 2:
            break
    return chips


def _retrieve(query: str) -> tuple[list[RetrievalHit], str, float]:
    for method in ("transformer", "embedding", "tfidf"):  # best first, degrading as artifacts go missing
        try:
            hits = retrieval.search(RetrievalRequest(query=query, method=method, top_k=RETRIEVAL_TOP_K)).results
        except HTTPException:
            continue
        return hits, method, _EVIDENCE[method](hits[0].score) if hits else 0.0
    return [], "none", 0.0


def _advisory(msg: str, crop: Optional[str], trace: list[TraceStep]) -> _Answer:
    query = f"{crop} {msg}" if crop and crop not in msg else msg
    hits, method, evidence = _step(trace, "retrieve", lambda: _retrieve(query), lambda r: (
        f"{len(r[0])} passages via {r[1]}; top evidence {r[2]:.2f}" if r[0] else "no retrieval index available"))
    if not hits:
        return _Answer([], "retrieval", 0.0)
    lines, full = _step(trace, "summarize", lambda: _advisory_lines(hits[0], query),
                        lambda r: f"{len(r[0])} lines (TextRank, query-biased)")
    seen, sources = set(), []
    for hit in hits[:SHOWN_HITS]:
        key = (hit.source.name, hit.source.url)
        if key not in seen:
            seen.add(key)
            sources.append(hit.source)
    follow_ups = _related_questions(hits, method, crop)
    if len(split_sentences(full)) > len(lines):  # only worth offering when the reply left sentences out
        follow_ups.append(FollowUp(text="पूरी सलाह का सारांश देखें", action="open_summarizer",
                                   params={"text": full}))
    resolved = mandi.resolve_crop(crop) if crop else None
    if resolved:
        follow_ups.append(FollowUp(text=f"{resolved} का मंडी भाव देखें", action="open_mandi",
                                   params={"crop": resolved}))
    return _Answer(lines, "retrieval", evidence, sources, hits[:SHOWN_HITS], follow_ups)


def _price(msg: str, candidates: list[str], intent_confidence: float, trace: list[TraceStep]) -> _Answer:
    # The message itself first: the CRF is trained on silver labels and sometimes tags a state as a CROP.
    resolved = mandi.find_crop(msg) or next((r for c in candidates if (r := mandi.resolve_crop(c))), None)
    if resolved is None:
        lines = ["आप किस फसल का भाव जानना चाहते हैं?", "जैसे: गेहूं, धान, मक्का, चना, सरसों, कपास, टमाटर, आलू या प्याज।"]
        follow_ups = [FollowUp(text=f"{c} का मंडी भाव बताइए") for c in ("गेहूं", "टमाटर", "प्याज")]
        return _Answer(lines, "clarify", intent_confidence, follow_ups=follow_ups)
    state = mandi.find_state(msg)
    try:
        p = _step(trace, "mandi", lambda: mandi.price(MandiPriceRequest(crop=resolved, state=state, days=7)),
                  lambda r: f"{r.crop_hi}: modal ₹{r.latest.modal_price} ({r.data_mode}, {len(r.series)} days)")
    except ResourceNotFound:
        where = f" ({state})" if state else ""
        return _Answer([f"{resolved} का भाव{where} अभी मेरे पास उपलब्ध नहीं है।",
                        "कृपया नजदीकी मंडी या Agmarknet पोर्टल पर भाव देखें।"], "mandi", intent_confidence,
                       follow_ups=_STARTER_FOLLOW_UPS)
    d = p.latest
    where = ", ".join(part for part in (p.market, p.state) if part != "कई राज्य")
    lines = [f"{p.crop_hi} का ताज़ा भाव ({where}, {d.date:%d-%m-%Y}): न्यूनतम ₹{d.min_price:,}, "
             f"अधिकतम ₹{d.max_price:,}, मॉडल ₹{d.modal_price:,} प्रति क्विंटल।"]
    if state and p.state != state:  # the mandi service widened the search beyond the asked state
        lines.append(f"{state} का भाव उपलब्ध नहीं था, इसलिए दूसरी मंडियों का भाव दिखाया गया है।")
    if len(p.series) > 1:
        lines.append(f"बीते {len(p.series)} दिनों में भाव {_TREND_HI[p.trend]} ({p.change_pct:+.1f}%)।")
    lines.append(p.advisory_hi)
    if p.data_mode in _DATA_NOTE_HI:
        lines.append(_DATA_NOTE_HI[p.data_mode])
    params = {"crop": resolved, **({"state": state} if state else {})}
    follow_ups = [
        FollowUp(text=f"{resolved} के भाव का चार्ट देखें", action="open_mandi", params=params),
        FollowUp(text="फसल बीमा योजना की जानकारी", action="open_schemes", params={"query": "फसल बीमा"}),
    ]
    return _Answer(lines, "mandi", intent_confidence, [p.source], follow_ups=follow_ups)


def _scheme(msg: str, intent_confidence: float, trace: list[TraceStep]) -> _Answer:
    found = _step(trace, "schemes", lambda: schemes.search(SchemesSearchRequest(query=msg, top_k=3)).results,
                  lambda r: ", ".join(f"{s.id} {s.score:.2f}" for s in r) or "no scheme matched")
    if not found:
        lines = ["मैं इन योजनाओं की जानकारी दे सकता हूं: पीएम-किसान, फसल बीमा, किसान क्रेडिट कार्ड, सोलर पंप, ड्रिप सिंचाई।",
                 "किसी एक योजना का नाम बताइए।"]
        return _Answer(lines, "clarify", intent_confidence, follow_ups=list(_STARTER_FOLLOW_UPS))
    s = found[0]
    lines = [f"{s.name_hi}: {s.benefit_hi}",
             "पात्रता: " + "; ".join(s.eligibility_hi[:3]) + "।",
             "ज़रूरी दस्तावेज़: " + ", ".join(s.documents_hi) + "।",
             f"आवेदन: {s.how_to_apply_hi}"]
    asks = [FollowUp(text=text) for key, text in _SCHEME_ASKS.items() if key != s.id][:2]
    follow_ups = [FollowUp(text="सभी मिलती-जुलती योजनाएं देखें", action="open_schemes", params={"query": msg}), *asks]
    # Scheme-name queries are short, so even a perfect match scores about 0.2-0.4 against a long passage.
    evidence = _clip(s.score / 0.2)
    sources = [SourceRef(name=s.ministry_hi, title=s.name_hi, url=s.url)]
    return _Answer(lines, "schemes", min(intent_confidence, evidence), sources, follow_ups=follow_ups)


# --- entry point ---------------------------------------------------------------------------------

def reply(req: ChatRequest) -> ChatResponse:
    msg = normalize(req.message)
    session_id = req.session_id or uuid.uuid4().hex[:12]
    trace: list[TraceStep] = [TraceStep(step="normalize", summary="NFC, zero-width removed, digits mapped",
                                        latency_ms=0.0)]

    def done(label: str, intent_confidence: float, entities: list[Entity], answer: _Answer) -> ChatResponse:
        fallback = answer.confidence < CONFIDENCE_THRESHOLD and answer.route != "greeting"
        if fallback and label == "weather":
            answer.lines, answer.route, answer.sources = list(WEATHER_LINES_HI), "weather", [WEATHER_SOURCE]
            answer.follow_ups, fallback = list(WEATHER_FOLLOW_UPS), False
        if fallback:
            answer.lines, answer.route, answer.sources = [FALLBACK_HI, FALLBACK_HINT_HI], "fallback", []
            answer.follow_ups = list(_STARTER_FOLLOW_UPS)
        body = "\n".join(answer.lines)
        return ChatResponse(
            session_id=session_id,
            # Appended to the text itself, not only the `disclaimer` field, so a voice client or a copy-paste
            # of the reply can never lose it.
            reply_hi=f"{body}\n\n{DISCLAIMER_HI}",
            intent=label, intent_confidence=round(intent_confidence, 4),
            confidence=round(answer.confidence, 4), fallback=fallback, route=answer.route,
            entities=entities, sources=answer.sources, retrieved=answer.retrieved,
            follow_ups=answer.follow_ups, disclaimer=DISCLAIMER_HI, trace=trace, mock=False,
        )

    if _is_greeting(msg):
        trace.append(TraceStep(step="intent", summary="greeting shortcut (no model call)", latency_ms=0.0))
        return done("general", 1.0, [], _Answer(GREETING_LINES, "greeting", 1.0, follow_ups=list(_STARTER_FOLLOW_UPS)))

    label, intent_confidence, _ = _step(trace, "intent", lambda: _classify(msg), lambda r: r[2])
    entities, _ = _step(trace, "ner", lambda: _entities(msg),
                                lambda r: f"{len(r[0])} entities ({r[1]}): " + ", ".join(f"{e.text}/{e.label}" for e in r[0]))
    crop = _crop_in(entities) or _crop_from_history(req)

    if label == "price":
        answer = _price(msg, [e.text for e in entities if e.label == "CROP"] + ([crop] if crop else []),
                        intent_confidence, trace)
    elif label == "scheme":
        answer = _scheme(msg, intent_confidence, trace)
    else:
        answer = _advisory(msg, crop, trace)
    trace.append(TraceStep(step="answer", summary=f"route={answer.route}, confidence={answer.confidence:.2f}, "
                                                  f"threshold={CONFIDENCE_THRESHOLD}", latency_ms=0.0))
    return done(label, intent_confidence, entities, answer)
