from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import LongText

# extractive: TextRank over word TF-IDF. embedding: the same graph algorithm over multilingual
# sentence-encoder vectors (the transformer path; still extractive, nothing is generated).
SummaryMethod = Literal["extractive", "embedding"]


class SummarizeRequest(BaseModel):
    text: LongText
    max_sentences: int = Field(3, ge=1, le=10)
    method: SummaryMethod = "extractive"

    model_config = ConfigDict(json_schema_extra={
        "examples": [{
            "text": "गेहूं की फसल में पीला रतुआ रोग होने पर पत्तियों पर पीली धारियां दिखाई देती हैं। "
                    "ठंडा और नम मौसम रोग के फैलाव के लिए अनुकूल होता है। "
                    "रोग दिखते ही प्रोपिकोनाज़ोल 25 ईसी की 1 मि.ली. मात्रा प्रति लीटर पानी में घोलकर छिड़काव करें।",
            "max_sentences": 2,
            "method": "extractive",
        }]
    })


class SentenceScore(BaseModel):
    index: int
    text: str
    score: float
    selected: bool


class SummarizeResponse(BaseModel):
    summary: str
    method: SummaryMethod
    sentences: list[SentenceScore]
    num_sentences_in: int
    num_sentences_out: int
    original_chars: int
    summary_chars: int
    original_words: int
    summary_words: int
    compression_ratio: float = Field(..., description="summary_words / original_words")
    note: Optional[str] = None
    mock: bool = False
