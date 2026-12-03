from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

EmbeddingModel = Literal["word2vec", "fasttext"]
ProjectionMethod = Literal["pca", "tsne"]
WordCategory = Literal["crop", "disease", "pesticide", "other"]

WordText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class EmbeddingCorpusInfo(BaseModel):
    """Training-corpus summary written next to the saved vectors."""

    num_docs: int = 0
    num_sentences: int = 0
    num_tokens: int = 0
    vocab_size: int = 0
    small_corpus: bool = False
    warning: Optional[str] = None


class NeighborsRequest(BaseModel):
    word: WordText
    model: EmbeddingModel = "fasttext"
    top_k: int = Field(10, ge=1, le=50)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"word": "गेहूं", "model": "fasttext", "top_k": 5}]
    })


class Neighbor(BaseModel):
    word: str
    score: float
    category: WordCategory = "other"


class NeighborsResponse(BaseModel):
    word: str
    model: EmbeddingModel
    in_vocab: bool
    subword_fallback: bool = Field(False, description="True when fastText answered an OOV word via char n-grams")
    neighbors: list[Neighbor]
    corpus: Optional[EmbeddingCorpusInfo] = None
    mock: bool = False


class AnalogyRequest(BaseModel):
    positive: list[WordText] = Field(..., min_length=1, max_length=3)
    negative: list[WordText] = Field(default_factory=list, max_length=3)
    model: EmbeddingModel = "fasttext"
    top_k: int = Field(10, ge=1, le=50)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{
            "positive": ["गेहूं", "धान"],
            "negative": ["सिंचाई"],
            "model": "fasttext",
            "top_k": 5,
        }]
    })


class AnalogyResponse(BaseModel):
    positive: list[str]
    negative: list[str]
    model: EmbeddingModel
    in_vocab: bool
    subword_fallback: bool = False
    results: list[Neighbor]
    note: Optional[str] = None
    corpus: Optional[EmbeddingCorpusInfo] = None
    mock: bool = False


class ProjectRequest(BaseModel):
    model: EmbeddingModel = "fasttext"
    method: ProjectionMethod = "pca"
    words: list[WordText] = Field(default_factory=list, max_length=200)
    top_n: int = Field(200, ge=10, le=500)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"model": "fasttext", "method": "pca", "words": [], "top_n": 200}]
    })


class ProjectPoint(BaseModel):
    word: str
    x: float
    y: float
    category: WordCategory = "other"
    in_vocab: bool = True


class ProjectResponse(BaseModel):
    model: EmbeddingModel
    method: ProjectionMethod
    points: list[ProjectPoint]
    explained_variance: list[float] = Field(default_factory=list)
    categories: dict[str, int] = Field(default_factory=dict)
    skipped_words: list[str] = Field(default_factory=list)
    note: Optional[str] = None
    corpus: Optional[EmbeddingCorpusInfo] = None
    mock: bool = False


class CompareRequest(BaseModel):
    word: WordText
    top_k: int = Field(10, ge=1, le=50)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"word": "टमाटर", "top_k": 10}]
    })


class CompareModelResult(BaseModel):
    model: EmbeddingModel
    in_vocab: bool
    subword_fallback: bool = False
    neighbors: list[Neighbor]


class CompareResponse(BaseModel):
    word: str
    models: list[CompareModelResult]
    overlap: list[str] = Field(default_factory=list)
    overlap_pct: float = 0.0
    same_top: bool = False
    note: Optional[str] = None
    corpus: Optional[EmbeddingCorpusInfo] = None
    mock: bool = False
