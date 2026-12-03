from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Hit, IntentLabel, QueryText

RetrievalMethod = Literal["tfidf", "embedding", "transformer"]


class RetrievalRequest(BaseModel):
    query: QueryText
    method: RetrievalMethod = "tfidf"
    top_k: int = Field(5, ge=1, le=20)
    category: Optional[IntentLabel] = None

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"query": "गेहूं की पत्तियों पर पीली धारियां", "method": "tfidf", "top_k": 3, "category": None}]
    })


class RetrievalResponse(BaseModel):
    query: str
    normalized_query: str
    method: RetrievalMethod
    results: list[Hit]
    latency_ms: float
    mock: bool = False
