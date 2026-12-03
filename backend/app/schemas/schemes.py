from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import QueryText

SchemeCategory = Literal[
    "income_support", "insurance", "credit", "energy", "soil", "irrigation",
    "machinery", "organic", "pension",
]


class SchemesSearchRequest(BaseModel):
    query: QueryText
    category: Optional[SchemeCategory] = None
    top_k: int = Field(3, ge=1, le=10)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"query": "फसल बीमा", "category": None, "top_k": 3}]
    })


class Scheme(BaseModel):
    id: str
    name_hi: str
    name_en: str
    ministry_hi: str
    category: SchemeCategory
    benefit_hi: str
    eligibility_hi: list[str]
    documents_hi: list[str]
    how_to_apply_hi: str
    url: Optional[str] = None
    score: float


class SchemesSearchResponse(BaseModel):
    query: str
    results: list[Scheme]
    mock: bool = False
