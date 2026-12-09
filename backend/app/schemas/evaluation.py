from typing import Literal, Optional

from pydantic import BaseModel, Field

ReportStatus = Literal["ok", "partial", "missing", "error"]
MetricUnit = Literal["ratio", "ppl", "count", "ms", "text"]
FindingTone = Literal["positive", "neutral", "warning", "critical"]
LimitationCategory = Literal[
    "wrong_advice", "data_bias", "small_data", "measurement", "coverage", "privacy",
]
LimitationSeverity = Literal["high", "medium", "low"]
SanityStatus = Literal["pass", "warn", "fail", "skip"]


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


# ------------------------------------------------------------------ report blocks


class CountItem(BaseModel):
    item: str
    count: int


class ReportModule(BaseModel):
    key: Literal["corpus", "embeddings", "lm", "ner", "intent", "retrieval"]
    label_hi: str
    label_en: str
    status: ReportStatus
    source: Optional[str] = None
    generated_at: Optional[str] = None
    note_hi: Optional[str] = None
    note_en: Optional[str] = None


class CorpusReport(BaseModel):
    status: ReportStatus
    source: Optional[str] = None
    generated_at: Optional[str] = None
    warning: Optional[str] = None
    num_docs: int = 0
    num_sentences: int = 0
    num_tokens: int = 0
    vocab_size: int = 0
    hapax_count: int = 0
    type_token_ratio: float = 0.0
    avg_doc_len_tokens: float = 0.0
    avg_sentence_len_tokens: float = 0.0
    english_or_codemixed_pct: float = 0.0
    numeric_token_pct: float = 0.0
    category_counts: dict[str, int] = Field(default_factory=dict)
    source_counts: dict[str, int] = Field(default_factory=dict)
    script_share: dict[str, float] = Field(default_factory=dict)
    top_terms: list[CountItem] = Field(default_factory=list)


class EmbeddingModelInfo(BaseModel):
    model: Literal["fasttext", "word2vec"]
    vocab_size: int = 0
    dim: int = 0


class EmbeddingCheck(BaseModel):
    key: str
    label_hi: str
    label_en: str
    status: SanityStatus
    detail_hi: str
    detail_en: str


class EmbeddingNeighbour(BaseModel):
    word: str
    category: str = "other"
    score: float = 0.0


class EmbeddingProbe(BaseModel):
    model: Literal["fasttext", "word2vec"]
    word: str
    category: str
    hit_rate: float = 0.0
    neighbours: list[EmbeddingNeighbour] = Field(default_factory=list)


class EmbeddingReport(BaseModel):
    status: ReportStatus
    source: Optional[str] = None
    generated_at: Optional[str] = None
    warning: Optional[str] = None
    num_docs: int = 0
    num_sentences: int = 0
    num_tokens: int = 0
    vocab_size: int = 0
    models: list[EmbeddingModelInfo] = Field(default_factory=list)
    checks: list[EmbeddingCheck] = Field(default_factory=list)
    probes: list[EmbeddingProbe] = Field(default_factory=list)
    probe_hit_rate: Optional[float] = None


class LMModelRow(BaseModel):
    model: str
    kind: Literal["ngram", "neural"]
    order: Optional[int] = None
    smoothing: str = ""
    train_perplexity: float
    val_perplexity: float
    test_perplexity: float
    num_ngrams: Optional[int] = None
    num_params: Optional[int] = None


class LMReport(BaseModel):
    status: ReportStatus
    source: Optional[str] = None
    generated_at: Optional[str] = None
    warning: Optional[str] = None
    num_sentences: int = 0
    train_sentences: int = 0
    val_sentences: int = 0
    test_sentences: int = 0
    vocab_size: int = 0
    test_oov_rate: float = 0.0
    small_corpus: bool = False
    models: list[LMModelRow] = Field(default_factory=list)
    best_model: Optional[str] = None
    best_test_perplexity: Optional[float] = None
    best_epoch: Optional[int] = None


class MicroScores(BaseModel):
    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0


class NerModelRow(BaseModel):
    model: str
    model_name: str = ""
    micro: MicroScores = Field(default_factory=MicroScores)
    macro_f1: float = 0.0
    token_accuracy: float = 0.0


class NerReport(BaseModel):
    status: ReportStatus
    source: Optional[str] = None
    generated_at: Optional[str] = None
    warning: Optional[str] = None
    silver: bool = False
    num_sentences: int = 0
    train_sentences: int = 0
    test_sentences: int = 0
    num_entities: int = 0
    test_entity_count: int = 0
    label_counts: dict[str, int] = Field(default_factory=dict)
    models: list[NerModelRow] = Field(default_factory=list)
    best_model: Optional[str] = None
    best_f1: Optional[float] = None


class IntentClassRow(BaseModel):
    label: str
    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0
    support: int = 0


class IntentModelRow(BaseModel):
    model: str
    model_name: str = ""
    accuracy: float = 0.0
    macro_f1: float = 0.0
    per_class: list[IntentClassRow] = Field(default_factory=list)
    confusion: Optional[ConfusionMatrix] = None
    accuracy_by_style: dict[str, float] = Field(default_factory=dict)
    cv_accuracy: Optional[float] = None
    cv_std: Optional[float] = None


class IntentReport(BaseModel):
    status: ReportStatus
    source: Optional[str] = None
    generated_at: Optional[str] = None
    warning: Optional[str] = None
    num_examples: int = 0
    train_examples: int = 0
    test_examples: int = 0
    label_counts: dict[str, int] = Field(default_factory=dict)
    style_counts: dict[str, int] = Field(default_factory=dict)
    models: list[IntentModelRow] = Field(default_factory=list)
    best_model: Optional[str] = None
    best_accuracy: Optional[float] = None


class RetrievalTypeRow(BaseModel):
    type: str
    n: int = 0
    recall_at_1: float = 0.0
    recall_at_3: float = 0.0
    recall_at_5: float = 0.0
    mrr: float = 0.0


class RetrievalMethodRow(BaseModel):
    method: Literal["tfidf", "embedding", "transformer"]
    label: str = ""
    recall_at_1: float = 0.0
    recall_at_3: float = 0.0
    recall_at_5: float = 0.0
    mrr: float = 0.0
    mean_ms: float = 0.0
    p50_ms: float = 0.0
    p95_ms: float = 0.0
    by_type: dict[str, RetrievalTypeRow] = Field(default_factory=dict)


class RetrievalReport(BaseModel):
    status: ReportStatus
    source: Optional[str] = None
    generated_at: Optional[str] = None
    warning: Optional[str] = None
    num_entries: int = 0
    by_origin: dict[str, int] = Field(default_factory=dict)
    by_category: dict[str, int] = Field(default_factory=dict)
    eval_questions: int = 0
    eval_by_type: dict[str, int] = Field(default_factory=dict)
    encoder: Optional[str] = None
    reranker: Optional[str] = None
    index: Optional[str] = None
    methods: list[RetrievalMethodRow] = Field(default_factory=list)
    method_errors: dict[str, str] = Field(default_factory=dict)
    best_method: Optional[str] = None
    best_mrr: Optional[float] = None


class Finding(BaseModel):
    id: str
    tone: FindingTone = "neutral"
    title_hi: str
    title_en: str
    body_hi: str
    body_en: str


class Limitation(BaseModel):
    key: str
    category: LimitationCategory
    severity: LimitationSeverity = "medium"
    title_hi: str
    title_en: str
    body_hi: str
    body_en: str


class EvaluationResponse(BaseModel):
    generated_at: str
    datasets: list[EvalDataset]
    metrics: list[EvalMetric]
    confusion: ConfusionMatrix
    error_examples: list[ErrorExample]
    summary_hi: str
    summary_en: str
    mock: bool = False

    # Module 12: aggregated module reports and report-ready narrative.
    schema_version: int = 2
    modules: list[ReportModule] = Field(default_factory=list)
    available_modules: int = 0
    missing_modules: list[str] = Field(default_factory=list)
    module_errors: dict[str, str] = Field(default_factory=dict)
    corpus: Optional[CorpusReport] = None
    embeddings: Optional[EmbeddingReport] = None
    lm: Optional[LMReport] = None
    ner: Optional[NerReport] = None
    intent: Optional[IntentReport] = None
    retrieval: Optional[RetrievalReport] = None
    findings: list[Finding] = Field(default_factory=list)
    limitations: list[Limitation] = Field(default_factory=list)
