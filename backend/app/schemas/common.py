import re
from typing import Annotated, Any, Literal, Optional

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

IntentLabel = Literal["disease", "price", "scheme", "weather", "general"]
EntityLabel = Literal[
    "CROP", "DISEASE", "SYMPTOM", "PLANT_PART", "PESTICIDE", "FERTILIZER", "LOCATION", "DOSAGE"
]

# C0 controls except tab/newline/CR, DEL, zero-width and bidi-control characters. hindi_text.normalize
# already drops the zero-width ones; doing it here too means "​" alone fails validation with a clear
# 422 instead of reaching a model as an empty string.
_INVISIBLE = re.compile(
    "[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f­​-‏‪-‮⁠-⁤⁦-⁩﻿]"
)


def strip_invisible(value: str) -> str:
    return _INVISIBLE.sub("", value).strip()


def _visible(value: str) -> str:
    value = strip_invisible(value)
    # Devanagari consonants/vowels and digits are alphanumeric; matras alone never form a word.
    if not any(ch.isalnum() for ch in value):
        raise ValueError("must contain at least one letter or digit")
    return value


def visible_text(max_length: int, min_length: int = 1) -> Any:
    """Free-text field: whitespace-stripped, invisible characters removed, at least one letter or digit."""
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length),
        AfterValidator(_visible),
    ]


QueryText = visible_text(1000)
TextInput = visible_text(5000)
LongText = visible_text(20000)
ShortName = visible_text(60)  # crop / state / district / market / single embedding word


class SourceRef(BaseModel):
    name: str = Field(..., description="Issuing body, e.g. KVK, ICAR, Agmarknet")
    title: Optional[str] = None
    url: Optional[str] = None
    doc_id: Optional[str] = None


class Entity(BaseModel):
    text: str
    label: EntityLabel
    start: int = Field(..., ge=0, description="Code-point offset into the normalized text")
    end: int = Field(..., ge=0, description="Exclusive end offset")
    score: float = Field(1.0, ge=0, le=1)


class Hit(BaseModel):
    doc_id: str
    rank: int = Field(..., ge=1)
    score: float
    title: str
    snippet: str
    category: IntentLabel
    source: SourceRef


class HealthResponse(BaseModel):
    status: str
    version: str
    use_mock: bool
    mock_modules: dict[str, bool]
    time: str
