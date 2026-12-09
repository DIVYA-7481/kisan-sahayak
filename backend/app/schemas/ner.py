from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import Entity, EntityLabel, TextInput
from app.schemas.evaluation import ConfusionMatrix

NerModel = Literal["crf", "transformer"]


class NerRequest(BaseModel):
    text: TextInput
    model: NerModel = "crf"

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"text": "पंजाब में गेहूं की पत्तियों पर पीला रतुआ दिख रहा है", "model": "crf"}]
    })


class NerResponse(BaseModel):
    text: str
    model: NerModel
    model_name: Optional[str] = None
    tokens: list[str]
    tags: list[str]
    entities: list[Entity]
    mock: bool = False


class NerCompareRequest(BaseModel):
    text: TextInput


class NerModelOutput(BaseModel):
    model: NerModel
    model_name: Optional[str] = None
    available: bool
    tags: list[str] = Field(default_factory=list)
    entities: list[Entity] = Field(default_factory=list)
    error: Optional[str] = None


class NerCompareResponse(BaseModel):
    text: str
    tokens: list[str]
    outputs: list[NerModelOutput]
    agreement: Optional[float] = Field(None, description="Share of tokens with identical tags in both models")
    mock: bool = False


class NerMetricsRequest(BaseModel):
    pass


class EntityMetric(BaseModel):
    label: EntityLabel
    precision: float
    recall: float
    f1: float
    support: int


class MicroScores(BaseModel):
    precision: float
    recall: float
    f1: float


class NerModelMetrics(BaseModel):
    model: NerModel
    model_name: str
    micro: MicroScores
    macro_f1: float
    token_accuracy: float
    per_label: list[EntityMetric]
    confusion: ConfusionMatrix


class NerDatasetInfo(BaseModel):
    num_sentences: int
    train_sentences: int
    test_sentences: int
    num_entities: int
    label_counts: dict[str, int]
    test_label_counts: dict[str, int]


class NerMetricsResponse(BaseModel):
    trained_at: Optional[str] = None
    silver: bool = False
    dataset: NerDatasetInfo
    models: list[NerModelMetrics]
    transformer_error: Optional[str] = None
    warning: Optional[str] = None
    mock: bool = False


# --------------------------------------------------------------- annotation tool

class AnnotationSpan(BaseModel):
    start: int = Field(..., ge=0)
    end: int = Field(..., gt=0)
    label: EntityLabel

    @model_validator(mode="after")
    def _ordered(self) -> "AnnotationSpan":
        if self.end <= self.start:
            raise ValueError("end must be greater than start")
        return self


class TokenSpan(BaseModel):
    text: str
    start: int
    end: int


class SentenceAnnotation(BaseModel):
    id: str = Field(..., min_length=1, max_length=200)
    text: TextInput
    doc_id: Optional[str] = None
    spans: list[AnnotationSpan] = Field(default_factory=list, max_length=200)
    updated_at: Optional[str] = None


class CorpusSentence(BaseModel):
    id: str
    doc_id: str
    source: Optional[str] = None
    category: Optional[str] = None
    text: str
    tokens: list[TokenSpan]
    suggestions: list[AnnotationSpan]
    annotation: Optional[SentenceAnnotation] = None


class SentencesRequest(BaseModel):
    offset: int = Field(0, ge=0)
    limit: int = Field(50, ge=1, le=1000)
    only_unannotated: bool = False


class SentencesResponse(BaseModel):
    total: int
    annotated: int
    target_min: int = 300
    target_max: int = 500
    offset: int
    sentences: list[CorpusSentence]
    mock: bool = False


class AnnotationsRequest(BaseModel):
    pass


class AnnotationsResponse(BaseModel):
    total: int
    annotations: list[SentenceAnnotation]
    label_counts: dict[str, int]
    mock: bool = False


class SaveAnnotationsRequest(BaseModel):
    annotations: list[SentenceAnnotation] = Field(..., max_length=5000)
    replace: bool = Field(False, description="True replaces the whole file; False merges by sentence id")


class SaveAnnotationsResponse(BaseModel):
    saved: int
    total: int
    label_counts: dict[str, int]
    files: dict[str, str]
    mock: bool = False
