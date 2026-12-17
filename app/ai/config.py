from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal[
    "correctness",
    "maintainability",
    "performance",
    "duplication",
    "testing",
    "readability",
    "error_handling",
    "conventions",
]


class Price(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    input_per_million: float = Field(ge=0)
    output_per_million: float = Field(ge=0)
    currency: str = Field(pattern="^[A-Z]{3}$")
    source: str | None = None
    effective: date | None = None


class Route(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    context: int = Field(default=32768, gt=0)
    languages: list[str] = []
    min_bytes: int = Field(default=0, ge=0)
    expected_ms: int | None = Field(default=None, gt=0)
    price: Price | None = None
