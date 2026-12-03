from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import Entity, Hit, IntentLabel, QueryText, SourceRef


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ChatRequest(BaseModel):
    message: QueryText
    session_id: Optional[str] = Field(None, max_length=64)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{
            "message": "गेहूं की पत्तियों पर पीली धारियां दिख रही हैं, क्या करें?",
            "session_id": None,
            "history": [],
        }]
    })


class TraceStep(BaseModel):
    step: str
    summary: str
    latency_ms: float


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    intent: IntentLabel
    intent_confidence: float
    entities: list[Entity]
    sources: list[SourceRef]
    retrieved: list[Hit]
    follow_ups: list[str]
    disclaimer: str
    trace: list[TraceStep]
    mock: bool = False
