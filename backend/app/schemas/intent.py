from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.common import IntentLabel, TextInput

IntentModel = Literal["tfidf_lr", "muril"]


class IntentRequest(BaseModel):
    text: TextInput
    model: IntentModel = "tfidf_lr"

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"text": "आज गेहूं का मंडी भाव क्या है", "model": "tfidf_lr"}]
    })


class IntentResponse(BaseModel):
    text: str
    model: IntentModel
    intent: IntentLabel
    confidence: float
    scores: dict[str, float]
    matched_keywords: list[str]
    mock: bool = False
