from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.common import Entity, TextInput

NerModel = Literal["crf", "muril"]


class NerRequest(BaseModel):
    text: TextInput
    model: NerModel = "crf"

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"text": "पंजाब में गेहूं की पत्तियों पर पीला रतुआ दिख रहा है", "model": "crf"}]
    })


class NerResponse(BaseModel):
    text: str
    model: NerModel
    tokens: list[str]
    tags: list[str]
    entities: list[Entity]
    mock: bool = False
