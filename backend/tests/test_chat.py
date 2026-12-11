import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app
from app.nlp import chat, intent, ner, retrieval
from app.schemas.chat import ChatRequest, ChatTurn
from app.schemas.common import Entity
from app.schemas.intent import IntentResponse
from app.schemas.ner import NerResponse
from app.schemas.retrieval import RetrievalHit, RetrievalResponse

client = TestClient(app)
DEMO = "टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?"
LONG_ADVISORY = [
    "टमाटर की पत्तियों पर काले धब्बे पछेती झुलसा रोग के लक्षण हैं।",
    "रोग ठंडे और नम मौसम में तेजी से फैलता है।",
    "संक्रमित पत्तियां हटाकर खेत से बाहर नष्ट करें।",
    "ऊपर से सिंचाई करने से बचें।",
    "मैंकोज़ेब जैसे अनुशंसित फफूंदनाशक का छिड़काव करें।",
    "बाजार में आज मंडी भाव स्थिर रहा।",
]


def _entry(entry_id, question, answer, origin, doc_id=None, crop="टमाटर"):
    return {"id": entry_id, "question": question, "answer": answer, "crop": crop, "category": "disease",
            "source": "KVK", "url": None, "origin": origin, "doc_id": doc_id}


def _hit(entry, rank, score):
    return RetrievalHit(
        doc_id=entry["id"], rank=rank, score=score, title=entry["question"], snippet=entry["answer"],
        category="disease", source={"name": "KVK", "title": entry["question"], "url": None, "doc_id": entry["id"]},
        question=entry["question"], answer=entry["answer"], crop=entry["crop"], origin=entry["origin"])


KB = [_entry(f"adv#{i}", "टमाटर झुलसा रोग", line, "advisory", "adv") for i, line in enumerate(LONG_ADVISORY, 1)] + [
    _entry("seed-1", "टमाटर में पत्ती मरोड़ का इलाज?", "सफेद मक्खी नियंत्रित करें।", "seed"),
    _entry("seed-2", "टमाटर में फल फटने का कारण?", "सिंचाई में अनियमितता से फल फटते हैं।", "seed"),
]


class Stub:
    """Replaces the model-backed stages so the orchestration logic is tested without any trained model."""

    def __init__(self, monkeypatch):
        self.label, self.scores, self.entities, self.logit = "disease", {}, [], 8.0
        self.top = KB[0]
        self.intent_calls = []
        monkeypatch.setattr(intent, "predict", self._intent)
        monkeypatch.setattr(ner, "predict", self._ner)
        monkeypatch.setattr(retrieval, "knowledge_base", lambda: KB)
        monkeypatch.setattr(retrieval, "search", self._search)

    def _intent(self, req):
        self.intent_calls.append(req.model)
        probs = self.scores.get(req.model, {self.label: 0.95})
        if probs is None:
            raise HTTPException(503, detail={"code": "INTENT_NOT_TRAINED", "message": "x"})
        rest = (1 - probs[self.label]) / 4
        full = {k: probs.get(k, rest) for k in ("disease", "price", "scheme", "weather", "general")}
        return IntentResponse(text=req.text, model=req.model, intent=self.label, confidence=full[self.label],
                              scores=full, matched_keywords=[])

    def _ner(self, req):
        return NerResponse(text=req.text, model=req.model, tokens=[], tags=[], entities=self.entities)

    def _search(self, req):
        others = [e for e in KB if e is not self.top and e["origin"] == "seed"]
        hits = [_hit(self.top, 1, self.logit)] + [_hit(e, i, self.logit - 1) for i, e in enumerate(others, 2)]
        return RetrievalResponse(query=req.query, normalized_query=req.query, method=req.method, results=hits,
                                 latency_ms=1.0)


@pytest.fixture
def stub(monkeypatch):
    return Stub(monkeypatch)


def _ask(text, history=()):
    return chat.reply(ChatRequest(message=text, history=list(history)))


def test_disease_answer_is_trimmed_to_four_lines_sourced_and_carries_the_disclaimer(stub):
    stub.entities = [Entity(text="टमाटर", label="CROP", start=0, end=5)]
    body = _ask(DEMO)
    assert body.route == "retrieval" and not body.fallback and body.intent == "disease"
    lines = body.reply_hi.split("\n\n")[0].split("\n")
    assert len(lines) == chat.SUMMARY_SENTENCES
    assert all(line in LONG_ADVISORY for line in lines)
    assert "बाजार में आज मंडी भाव स्थिर रहा।" not in lines  # query-biased TextRank drops the off-topic line
    assert body.reply_hi.endswith(chat.DISCLAIMER_HI) and body.disclaimer == chat.DISCLAIMER_HI
    assert body.sources[0].name == "KVK" and body.retrieved and body.entities[0].label == "CROP"
    actions = [f.action for f in body.follow_ups]
    assert "open_summarizer" in actions and "open_mandi" in actions  # sentences were left out, and the crop is priced
    assert body.follow_ups[0].action == "ask" and body.follow_ups[0].text.startswith("टमाटर में")


def test_short_seed_answer_is_shown_whole_without_a_summarizer_chip(stub):
    stub.top = KB[6]
    body = _ask("टमाटर में पत्ती मरोड़")
    assert body.reply_hi.split("\n\n")[0] == KB[6]["answer"]
    assert "open_summarizer" not in [f.action for f in body.follow_ups]


def test_forecast_question_without_evidence_points_to_imd_instead_of_the_generic_fallback(stub):
    stub.label, stub.logit = "weather", -5.0
    body = _ask("कल बारिश होगी क्या")
    assert body.route == "weather" and not body.fallback and body.intent == "weather"
    assert "मेघदूत" in body.reply_hi and "पक्का नहीं पता" not in body.reply_hi
    assert body.sources[0].url == "https://mausam.imd.gov.in/" and body.reply_hi.endswith(chat.DISCLAIMER_HI)


def test_weak_retrieval_evidence_gives_the_fixed_fallback_and_keeps_the_disclaimer(stub):
    stub.logit = -5.0
    body = _ask("क्रिकेट मैच का स्कोर क्या है")
    assert body.fallback and body.route == "fallback" and body.confidence < chat.CONFIDENCE_THRESHOLD
    assert body.reply_hi.startswith("मुझे पक्का नहीं पता, कृपया अपने नजदीकी KVK से संपर्क करें")
    assert body.reply_hi.endswith(chat.DISCLAIMER_HI) and body.sources == []


def test_intent_confidence_is_the_lower_of_the_two_models(stub):
    stub.scores = {"muril": {"disease": 0.999}, "tfidf_lr": {"disease": 0.30}}
    body = _ask(DEMO)
    assert body.intent_confidence == pytest.approx(0.30) and stub.intent_calls == ["muril", "tfidf_lr"]
    assert not body.fallback  # retrieval intents are gated by retrieval evidence, not by intent confidence


def test_missing_intent_models_degrade_instead_of_failing(stub):
    stub.scores = {"muril": None, "tfidf_lr": None}
    body = _ask(DEMO)
    assert body.intent == "general" and body.intent_confidence == 0.0 and body.route == "retrieval"


def test_greeting_skips_every_model(stub):
    body = _ask("नमस्ते")
    assert body.route == "greeting" and body.confidence == 1.0 and not body.fallback
    assert stub.intent_calls == [] and body.reply_hi.endswith(chat.DISCLAIMER_HI)


@pytest.fixture
def mandi_data(tmp_path, monkeypatch):
    (tmp_path / "mandi").mkdir()
    (tmp_path / "mandi" / "sample_prices.csv").write_text(
        "state,district,market,commodity,variety,arrival_date,min_price,max_price,modal_price\n"
        "Haryana,Karnal,Karnal,Wheat,Other,2026-11-01,2000,2400,2200\n"
        "Haryana,Karnal,Karnal,Wheat,Other,2026-11-02,2100,2500,2300\n", encoding="utf-8")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("DATA_GOV_API_KEY", raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", None)  # ignore a real key in .env
    get_settings.cache_clear()
    try:
        yield
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_price_route_uses_mandi_data_and_admits_when_it_is_sample_data(stub, mandi_data):
    stub.label = "price"
    # The CRF sometimes tags a state as CROP; the crop must still be found from the message itself.
    stub.entities = [Entity(text="हरियाणा", label="CROP", start=0, end=7)]
    body = _ask("हरियाणा में गेहूं का भाव क्या है")
    assert body.route == "mandi" and body.sources[0].name.startswith("नमूना")
    assert "₹2,100" in body.reply_hi and "₹2,500" in body.reply_hi and "₹2,300" in body.reply_hi
    assert "नमूना डेटा" in body.reply_hi and body.reply_hi.endswith(chat.DISCLAIMER_HI)
    chart = next(f for f in body.follow_ups if f.action == "open_mandi")
    assert chart.params == {"crop": "गेहूं", "state": "हरियाणा"}


def test_price_route_without_a_crop_asks_which_crop(stub, mandi_data):
    stub.label = "price"
    body = _ask("आज मंडी भाव बताइए")
    assert body.route == "clarify" and "किस फसल" in body.reply_hi and not body.fallback


def test_price_route_takes_the_crop_from_history(stub, mandi_data):
    stub.label = "price"
    history = [ChatTurn(role="user", content="गेहूं के बारे में बताओ")]
    stub.entities = [Entity(text="गेहूं", label="CROP", start=0, end=4)]
    body = _ask("और उसका भाव?", history)
    assert body.route == "mandi" and "गेहूं का ताज़ा भाव" in body.reply_hi


def test_price_for_a_state_without_rows_shows_other_markets_and_says_so(stub, mandi_data):
    stub.label = "price"
    body = _ask("पंजाब में गेहूं का भाव क्या है")
    assert body.route == "mandi" and "₹2,300" in body.reply_hi
    assert "पंजाब का भाव उपलब्ध नहीं था" in body.reply_hi and "(Karnal, हरियाणा" in body.reply_hi


def test_price_for_a_crop_with_no_rows_says_so(stub, mandi_data):
    stub.label = "price"
    body = _ask("प्याज का भाव")
    assert body.route == "mandi" and "उपलब्ध नहीं" in body.reply_hi


def test_scheme_route_lists_eligibility_documents_and_the_official_link(stub):
    stub.label = "scheme"
    body = _ask("फसल बीमा कैसे मिलेगा")
    text = body.reply_hi
    assert body.route == "schemes" and "प्रधानमंत्री फसल बीमा योजना" in text
    assert "पात्रता:" in text and "ज़रूरी दस्तावेज़:" in text and "आवेदन:" in text
    assert body.sources[0].url == "https://pmfby.gov.in/"
    assert any(f.action == "open_schemes" for f in body.follow_ups)


def test_scheme_intent_with_no_matching_scheme_is_a_clarification_not_a_guess(stub):
    stub.label = "scheme"
    assert _ask("क्रिकेट मैच का स्कोर").route in ("clarify", "fallback")


def test_endpoint_in_real_mode_returns_the_documented_json_shape(stub, monkeypatch):
    monkeypatch.setenv("USE_MOCK_CHAT", "false")
    get_settings.cache_clear()
    try:
        body = client.post("/api/v1/chat", json={"message": DEMO}).json()
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
    assert set(body) >= {"reply_hi", "intent", "entities", "sources", "confidence", "follow_ups", "disclaimer",
                         "fallback", "route", "retrieved", "trace", "session_id", "intent_confidence"}
    assert body["mock"] is False and body["reply_hi"].endswith(body["disclaimer"])
    assert {"text", "action", "params"} <= set(body["follow_ups"][0])
