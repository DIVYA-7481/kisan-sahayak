from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import TextInput

LMName = Literal["unigram", "bigram", "trigram", "muril", "indicbert"]


class PerplexityRequest(BaseModel):
    text: TextInput
    models: list[LMName] = Field(default_factory=lambda: ["trigram"], min_length=1, max_length=5)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"text": "गेहूं की फसल में पीला रतुआ रोग लगा है।", "models": ["trigram", "muril"]}]
    })


class TokenScore(BaseModel):
    token: str
    log_prob: float


class LMResult(BaseModel):
    model: LMName
    metric: Literal["perplexity", "pseudo_perplexity"]
    perplexity: float
    avg_log_prob: float
    num_tokens: int
    token_scores: list[TokenScore]


class PerplexityResponse(BaseModel):
    text: str
    results: list[LMResult]
    mock: bool = False
