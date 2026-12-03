from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field, StringConstraints

IntentLabel = Literal["disease", "price", "scheme", "weather", "general"]
EntityLabel = Literal[
    "CROP", "DISEASE", "SYMPTOM", "PLANT_PART", "PESTICIDE", "FERTILIZER", "LOCATION", "DOSAGE"
]

QueryText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
TextInput = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)]


class SourceRef(BaseModel):
    name: str = Field(..., description="Issuing body, e.g. KVK, ICAR, Agmarknet")
    title: Optional[str] = None
    url: Optional[str] = None
    doc_id: Optional[str] = None


class Entity(BaseModel):
    text: str
    label: EntityLabel
    start: int = Field(..., ge=0, description="Code-point offset into the normalized text")
    end: int = Field(..., ge=0, description="Exclusive end offset")
    score: float = Field(1.0, ge=0, le=1)


class Hit(BaseModel):
    doc_id: str
    rank: int = Field(..., ge=1)
    score: float
    title: str
    snippet: str
    category: IntentLabel
    source: SourceRef


class HealthResponse(BaseModel):
    status: str
    version: str
    use_mock: bool
    mock_modules: dict[str, bool]
    time: str
