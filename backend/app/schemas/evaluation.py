from typing import Optional

from pydantic import BaseModel, Field


class EvaluationRequest(BaseModel):
    include_examples: bool = True


class EvalDataset(BaseModel):
    key: str
    label_hi: str
    label_en: str
    num_examples: int = Field(..., ge=0)


class EvalMetric(BaseModel):
    task: str
    name_hi: str
    name_en: str
    value: float
    baseline: Optional[float] = None
    unit: str = ""
    higher_is_better: bool = True
    note_hi: Optional[str] = None
    note_en: Optional[str] = None


class ConfusionMatrix(BaseModel):
    labels: list[str]
    matrix: list[list[int]]


class ErrorExample(BaseModel):
    task: str
    input: str
    expected: str
    predicted: str
    note_hi: str
    note_en: str


class EvaluationResponse(BaseModel):
    generated_at: str
    datasets: list[EvalDataset]
    metrics: list[EvalMetric]
    confusion: ConfusionMatrix
    error_examples: list[ErrorExample]
    summary_hi: str
    summary_en: str
    mock: bool = False
