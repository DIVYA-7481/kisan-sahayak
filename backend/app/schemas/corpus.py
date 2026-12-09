from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import IntentLabel


class CorpusStatsRequest(BaseModel):
    category: Optional[IntentLabel] = Field(None, description="Restrict to one document category")
    source: Optional[str] = Field(None, max_length=100, description="Restrict to one source, e.g. KVK, ICAR")
    top_n: int = Field(20, ge=1, le=200)
    remove_stopwords: bool = False
    ngram: int = Field(2, ge=2, le=3)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"category": None, "source": None, "top_n": 10, "remove_stopwords": True, "ngram": 2}]
    })


class CorpusAnalyzeRequest(BaseModel):
    """A text file uploaded from the dashboard, analysed with the real pipeline."""

    filename: str = Field("uploaded.txt", max_length=200)
    text: str = Field(..., min_length=1, max_length=2_000_000)
    top_n: int = Field(20, ge=1, le=200)
    remove_stopwords: bool = False
    ngram: int = Field(2, ge=2, le=3)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{
            "filename": "advisory.txt",
            "text": "गेहूं में पीला रतुआ रोग है। प्रोपिकोनाज़ोल 1 मि.ली. प्रति लीटर पानी में छिड़कें।",
            "top_n": 20,
            "remove_stopwords": False,
            "ngram": 2,
        }]
    })


class FreqItem(BaseModel):
    item: str
    count: int


class WordFrequencyItem(BaseModel):
    rank: int = Field(..., ge=1)
    item: str
    count: int = Field(..., ge=1)


class ZipfPoint(BaseModel):
    rank: int
    freq: int


class HistBin(BaseModel):
    lower: int
    upper: Optional[int] = None
    count: int


class LengthBin(HistBin):
    share: float = Field(0.0, ge=0, le=1)


class LengthSummary(BaseModel):
    mean: float
    median: float
    p90: float
    min: int
    max: int


class CoveragePoint(BaseModel):
    target: float = Field(..., ge=0, le=1)
    types: int
    tokens: int
    share: float = Field(..., ge=0, le=1)


class ScriptShare(BaseModel):
    devanagari: float
    latin: float
    numeric: float


class CorpusStatsResponse(BaseModel):
    schema_version: int = 1
    num_docs: int
    num_sentences: int
    num_tokens: int
    vocab_size: int
    hapax_count: int
    type_token_ratio: float
    avg_doc_len_tokens: float
    avg_sentence_len_tokens: float
    category_counts: dict[str, int]
    source_counts: dict[str, int]
    top_tokens: list[FreqItem]
    ngram: int
    top_ngrams: list[FreqItem]
    zipf: list[ZipfPoint]
    word_frequency: list[WordFrequencyItem] = Field(default_factory=list)
    coverage_curve: list[CoveragePoint] = Field(default_factory=list)
    doc_length_histogram: list[HistBin]
    sentence_length_distribution: list[LengthBin] = Field(default_factory=list)
    sentence_length_summary: Optional[LengthSummary] = None
    word_length_distribution: list[LengthBin] = Field(default_factory=list)
    word_length_summary: Optional[LengthSummary] = None
    script_share: ScriptShare
    token_script_share: ScriptShare = Field(
        default_factory=lambda: ScriptShare(devanagari=0.0, latin=0.0, numeric=0.0)
    )
    english_or_codemixed_pct: float = 0.0
    numeric_token_pct: float = 0.0
    top_units: list[FreqItem] = Field(default_factory=list)
    top_chemicals: list[FreqItem] = Field(default_factory=list)
    code_mixed_examples: list[str]
    generated_at: Optional[str] = None
    mock: bool = False
