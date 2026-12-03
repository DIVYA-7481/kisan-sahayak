import datetime as dt
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import SourceRef

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class MandiPriceRequest(BaseModel):
    crop: Name
    market: Optional[Name] = None
    state: Optional[Name] = None
    days: int = Field(7, ge=1, le=90)

    model_config = ConfigDict(json_schema_extra={
        "examples": [{"crop": "गेहूं", "market": None, "state": None, "days": 7}]
    })


class PricePoint(BaseModel):
    date: dt.date
    min_price: int
    max_price: int
    modal_price: int


class MandiPriceResponse(BaseModel):
    crop: str
    crop_hi: str
    market: str
    state: str
    unit: str = "₹/क्विंटल"
    latest: PricePoint
    series: list[PricePoint]
    trend: Literal["up", "down", "stable"]
    change_pct: float
    advisory_hi: str
    source: SourceRef
    mock: bool = False
