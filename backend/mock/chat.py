import uuid
from typing import Optional

from app.errors import ResourceNotFound
from app.nlp.hindi_text import normalize
from app.schemas.chat import ChatRequest, ChatResponse, FollowUp, TraceStep
from app.schemas.common import Entity, Hit, SourceRef
from app.schemas.intent import IntentRequest
from app.schemas.mandi import MandiPriceRequest
from app.schemas.ner import NerRequest
from app.schemas.schemes import SchemesSearchRequest
from mock import intent as m_intent
from mock import mandi as m_mandi
from mock import ner as m_ner
from mock import retrieval as m_retrieval
from mock import schemes as m_schemes
from mock.data import DISCLAIMER_HI, DOC_BY_ID, FOLLOW_UPS, GREETING_HI, SCHEMES

_TREND_HI = {"up": "बढ़ा", "down": "घटा", "stable": "लगभग स्थिर रहा"}


def _crop_from(entities: list[Entity]) -> Optional[str]:
    return next((e.text for e in entities if e.label == "CROP"), None)


def _crop_from_history(req: ChatRequest) -> Optional[str]:
    for turn in reversed(req.history):
        if turn.role == "user":
            crop = _crop_from(m_ner.predict(NerRequest(text=turn.content)).entities)
            if crop:
                return crop
    return None


def _price_reply(crop: Optional[str]) -> tuple[str, list[SourceRef]]:
    crop = crop or "गेहूं"
    try:
        p = m_mandi.price(MandiPriceRequest(crop=crop, days=7))
    except ResourceNotFound:
        return (f"{crop} का भाव मेरे नमूना डेटा में उपलब्ध नहीं है। आप गेहूं, धान, मक्का, चना, सरसों, "
                "कपास, टमाटर, आलू या प्याज का भाव पूछ सकते हैं।"), []
    d = p.latest
    text = (f"{p.crop_hi} का ताज़ा भाव ({p.market}, {p.state}, {d.date:%d-%m-%Y}): न्यूनतम ₹{d.min_price:,}, "
            f"अधिकतम ₹{d.max_price:,} और मॉडल भाव ₹{d.modal_price:,} प्रति क्विंटल है। "
            f"बीते {len(p.series)} दिनों में भाव {_TREND_HI[p.trend]} ({p.change_pct:+.1f}%)।\n\n{p.advisory_hi}")
    return text, [p.source]


def _scheme_reply(msg: str) -> tuple[str, list[SourceRef]]:
    found = m_schemes.search(SchemesSearchRequest(query=msg, top_k=1)).results
    if not found:
        names = ", ".join(s["name_hi"] for s in SCHEMES[:4])
        return (f"किसानों के लिए कुछ प्रमुख योजनाएं: {names}। किसी एक योजना का नाम बताइए, "
                "उसकी जानकारी उपलब्ध कराई जाएगी।"), []
    s = found[0]
    text = f"{s.name_hi}: {s.benefit_hi}\n\nआवेदन कैसे करें: {s.how_to_apply_hi}"
    return text, [SourceRef(name=f"{s.ministry_hi} (नमूना)", title=s.name_hi, url=s.url)]


def _doc_reply(query: str, hits: list[Hit], crop: Optional[str]) -> tuple[str, list[SourceRef]]:
    if not hits:
        return ("माफ़ कीजिए, इस सवाल का सटीक उत्तर मेरे पास नहीं है। कृपया फसल का नाम और समस्या का विवरण बताएं, "
                "या अपने नजदीकी KVK से संपर्क करें।"), []
    lead = (f"{crop} के बारे में आपकी समस्या के लिए यह जानकारी उपयोगी है:" if crop
            else "आपके सवाल से जुड़ी यह जानकारी मिली है:")
    body = " ".join(m_retrieval.best_sentences(DOC_BY_ID[hits[0].doc_id]["text"], query, 3))
    return f"{lead}\n\n{body}", [h.source for h in hits[:2]]


def reply(req: ChatRequest) -> ChatResponse:
    msg = normalize(req.message)
    intent = m_intent.predict(IntentRequest(text=msg))
    ner = m_ner.predict(NerRequest(text=msg))
    crop = _crop_from(ner.entities) or _crop_from_history(req)
    label = intent.intent

    hits: list[Hit] = []
    sources: list[SourceRef] = []
    if label == "price":
        text, sources = _price_reply(crop)
    elif label == "scheme":
        text, sources = _scheme_reply(msg)
    elif label == "general":
        text = GREETING_HI
    else:
        query = f"{crop} {msg}" if crop and crop not in msg else msg
        hits = (m_retrieval.search_docs(query, "transformer", 3, label)
                or m_retrieval.search_docs(query, "transformer", 3, None))
        text, sources = _doc_reply(query, hits, crop)

    shown_crop = crop or "फसल"
    fallback = label in ("disease", "weather") and not hits
    route = ("fallback" if fallback else "mandi" if label == "price" else "schemes" if label == "scheme"
             else "greeting" if label == "general" else "retrieval")
    return ChatResponse(
        session_id=req.session_id or uuid.uuid4().hex[:12],
        reply_hi=f"{text}\n\n{DISCLAIMER_HI}", intent=label, intent_confidence=intent.confidence,
        confidence=0.2 if fallback else intent.confidence, fallback=fallback, route=route,
        entities=ner.entities, sources=sources,
        retrieved=[m_retrieval._as_retrieval_hit(h, []) for h in hits],
        follow_ups=[FollowUp(text=f.format(crop=shown_crop)) for f in FOLLOW_UPS[label]],
        disclaimer=DISCLAIMER_HI,
        trace=[
            TraceStep(step="normalize", summary="NFC, zero-width removed, digits mapped", latency_ms=0.4),
            TraceStep(step="intent", summary=f"{label} ({intent.confidence:.2f})", latency_ms=1.2),
            TraceStep(step="ner", summary=f"{len(ner.entities)} entities", latency_ms=2.1),
            TraceStep(step="retrieve", summary=f"{len(hits)} docs (transformer)", latency_ms=6.8 if hits else 0.0),
            TraceStep(step="answer", summary="template answer + sources + follow-ups", latency_ms=3.5),
        ],
        mock=True,
    )
