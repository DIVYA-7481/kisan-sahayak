from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Entity, IntentLabel, QueryText, SourceRef, visible_text
from app.schemas.retrieval import RetrievalHit


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: visible_text(2000)


class ChatRequest(BaseModel):
    message: QueryText
    session_id: Optional[str] = Field(None, max_length=64, pattern=r"^[A-Za-z0-9_.:-]*$")
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{
            "message": "टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?",
            "session_id": None,
            "history": [],
        }]
    })


class TraceStep(BaseModel):
    step: str
    summary: str
    latency_ms: float


class FollowUp(BaseModel):
    """A tappable suggestion. ``ask`` sends ``text`` as the next message; ``open_*`` deep-links into the
    Mandi / Schemes / Summarizer page (``params`` pre-fills its form)."""
    text: str
    action: Literal["ask", "open_mandi", "open_schemes", "open_summarizer"] = "ask"
    params: dict[str, str] = Field(default_factory=dict)


ChatRoute = Literal["retrieval", "mandi", "schemes", "weather", "greeting", "clarify", "fallback"]


class ChatResponse(BaseModel):
    session_id: str
    reply_hi: str
    intent: IntentLabel
    intent_confidence: float
    confidence: float = Field(..., description="Overall confidence in the answer, 0-1; below the threshold the reply is the fallback")
    fallback: bool
    route: ChatRoute
    entities: list[Entity]
    sources: list[SourceRef]
    retrieved: list[RetrievalHit]
    follow_ups: list[FollowUp]
    disclaimer: str
    trace: list[TraceStep]
    mock: bool = False
