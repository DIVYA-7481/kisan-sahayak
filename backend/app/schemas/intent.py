from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import IntentLabel, TextInput
from app.schemas.evaluation import ConfusionMatrix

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
    model_name: Optional[str] = None
    intent: IntentLabel
    confidence: float
    scores: dict[str, float]
    matched_keywords: list[str]
    mock: bool = False


class IntentMetricsRequest(BaseModel):
    pass


class ClassMetric(BaseModel):
    label: IntentLabel
    precision: float
    recall: float
    f1: float
    support: int


class MisclassifiedExample(BaseModel):
    text: str
    expected: IntentLabel
    predicted: IntentLabel
    confidence: float
    style: Literal["dev", "hin", "mix"]


class CrossValidation(BaseModel):
    folds: int
    accuracy_mean: float
    accuracy_std: float
    macro_f1_mean: float


class IntentModelMetrics(BaseModel):
    model: IntentModel
    model_name: str
    accuracy: float
    macro_f1: float
    per_class: list[ClassMetric]
    confusion: ConfusionMatrix
    misclassified: list[MisclassifiedExample]
    accuracy_by_style: dict[str, float] = Field(default_factory=dict)
    cross_validation: Optional[CrossValidation] = None


class IntentDatasetInfo(BaseModel):
    num_examples: int
    train_examples: int
    test_examples: int
    label_counts: dict[str, int]
    style_counts: dict[str, int]
    test_label_counts: dict[str, int]


class IntentMetricsResponse(BaseModel):
    trained_at: Optional[str] = None
    dataset: IntentDatasetInfo
    models: list[IntentModelMetrics]
    transformer_error: Optional[str] = None
    warning: Optional[str] = None
    mock: bool = False
