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


class HighlightSpan(BaseModel):
    field: Literal["question", "answer"]
    start: int = Field(..., ge=0, description="Code-point offset into the returned field")
    end: int = Field(..., ge=0, description="Exclusive end offset")


class RetrievalHit(Hit):
    """A knowledge-base entry. ``title`` is the question and ``snippet`` a truncated ``answer``."""
    question: str = ""
    answer: str = ""
    crop: Optional[str] = None
    origin: Optional[Literal["advisory", "kcc", "seed"]] = None
    matched_terms: list[str] = Field(default_factory=list, description="Query words found in the entry")
    highlights: list[HighlightSpan] = Field(default_factory=list)


class RetrievalResponse(BaseModel):
    query: str
    normalized_query: str
    method: RetrievalMethod
    results: list[RetrievalHit]
    latency_ms: float
    score_kind: str = ""
    mock: bool = False


class RetrievalMetricsRequest(BaseModel):
    pass


class RetrievalAggregate(BaseModel):
    n: int
    recall_at_1: float
    recall_at_3: float
    recall_at_5: float
    mrr: float


class RetrievalLatency(BaseModel):
    mean_ms: float
    p50_ms: float
    p95_ms: float


class RetrievalMethodMetrics(RetrievalAggregate):
    method: RetrievalMethod
    label: str
    description: str
    latency: RetrievalLatency
    by_type: dict[str, RetrievalAggregate] = Field(default_factory=dict)


class RetrievalKbInfo(BaseModel):
    num_entries: int
    by_origin: dict[str, int]
    by_category: dict[str, int]
    eval_questions: int
    eval_by_type: dict[str, int]


class RetrievalModelsInfo(BaseModel):
    encoder: Optional[str] = None
    reranker: Optional[str] = None
    embedding_dim: Optional[int] = None
    index: Optional[str] = None
    rerank_depth: int


class RetrievalGold(BaseModel):
    id: str
    question: str
    answer: str


class RetrievalRanked(BaseModel):
    id: str
    question: str
    score: float
    is_gold: bool


class RetrievalOutcome(BaseModel):
    method: RetrievalMethod
    rank: Optional[int] = Field(None, description="Rank of the first gold entry; null if not retrieved")
    top: list[RetrievalRanked]


class RetrievalFailure(BaseModel):
    id: str
    query: str
    type: str
    gold: list[RetrievalGold]
    outcomes: list[RetrievalOutcome]


class RetrievalMetricsResponse(BaseModel):
    built_at: Optional[str] = None
    kb: RetrievalKbInfo
    models: RetrievalModelsInfo
    methods: list[RetrievalMethodMetrics]
    failures: list[RetrievalFailure]
    method_errors: dict[str, str] = Field(default_factory=dict)
    warning: Optional[str] = None
    mock: bool = False
