from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import TextInput

LMName = Literal["unigram", "bigram", "trigram", "fourgram", "lstm"]
LM_NAMES: tuple[str, ...] = ("unigram", "bigram", "trigram", "fourgram", "lstm")


class PerplexityRequest(BaseModel):
    text: Optional[TextInput] = None
    models: list[LMName] = Field(default_factory=lambda: list(LM_NAMES), min_length=1, max_length=5)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"text": "गेहूं की फसल में पीला रतुआ रोग लगा है।", "models": ["trigram", "lstm"]}]
    })


class TokenScore(BaseModel):
    token: str
    log_prob: float
    oov: bool = False
    boundary: bool = Field(False, description="True for the end-of-sentence symbol </s>")


class LMResult(BaseModel):
    model: LMName
    metric: Literal["perplexity"] = "perplexity"
    perplexity: float
    avg_log_prob: float
    num_tokens: int
    token_scores: list[TokenScore]


class ModelEvaluation(BaseModel):
    model: LMName
    kind: Literal["ngram", "neural"]
    order: Optional[int] = None
    smoothing: str
    train_perplexity: float
    val_perplexity: float
    test_perplexity: float
    num_ngrams: Optional[int] = None
    num_params: Optional[int] = None


class LossPoint(BaseModel):
    epoch: int
    train_loss: float
    val_loss: float
    val_perplexity: float


class LMCorpusInfo(BaseModel):
    num_sentences: int
    train_sentences: int
    val_sentences: int
    test_sentences: int
    train_tokens: int
    vocab_size: int
    test_oov_rate: float
    small_corpus: bool
    warning: Optional[str] = None
    trained_at: Optional[str] = None


class PerplexityResponse(BaseModel):
    text: Optional[str] = None
    results: list[LMResult]
    evaluation: list[ModelEvaluation]
    loss_curve: list[LossPoint]
    best_epoch: Optional[int] = None
    corpus: Optional[LMCorpusInfo] = None
    notes: list[str] = Field(default_factory=list)
    mock: bool = False


class GenerateRequest(BaseModel):
    text: TextInput = Field(..., description="Seed text; the last sentence is the model's history")
    model: LMName = "trigram"
    top_k: int = Field(5, ge=1, le=20)
    num_words: int = Field(5, ge=0, le=30, description="Greedy continuation length (0 = candidates only)")

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"text": "गेहूं की फसल में", "model": "trigram", "top_k": 5, "num_words": 5}]
    })


class Candidate(BaseModel):
    token: str
    prob: float
    log_prob: float


class GenerationStep(BaseModel):
    token: str
    prob: float


class GenerateResponse(BaseModel):
    seed: str
    model: LMName
    context: list[str]
    candidates: list[Candidate]
    continuation: list[GenerationStep]
    generated_text: str
    mock: bool = False


class ScoreRequest(BaseModel):
    text: TextInput
    model: LMName = "trigram"

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"text": "गेहूं की फसल में पीला रतुआ रोग लगा है।", "model": "lstm"}]
    })


class ScoreResponse(BaseModel):
    text: str
    model: LMName
    tokens: list[TokenScore]
    perplexity: float
    total_log_prob: float
    avg_log_prob: float
    num_tokens: int
    num_oov: int
    mock: bool = False
