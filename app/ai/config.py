from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

BUILD_ENDPOINT = "https://integrate.api.nvidia.com/v1"
BUILD_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
BUILD_SOURCE = "NVIDIA Build prototype - account holder confirmed"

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
    tier: Literal["commercial", "nvidia_build_free"] = "commercial"

    @model_validator(mode="before")
    @classmethod
    def validate_free_rates(cls, data: Any) -> Any:
        if isinstance(data, dict) and data.get("tier") == "nvidia_build_free":
            rates = (data.get("input_per_million"), data.get("output_per_million"))
            if any(type(rate) not in (int, float) or rate != 0 for rate in rates):
                raise ValueError("NVIDIA Build requires explicit numeric zero rates")
            if data.get("currency") != "USD" or data.get("source") != BUILD_SOURCE:
                raise ValueError(
                    "NVIDIA Build requires USD and account holder confirmation"
                )
        return data


class Route(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    context: int = Field(default=32768, gt=0)
    languages: list[str] = []
    min_bytes: int = Field(default=0, ge=0)
    expected_ms: int | None = Field(default=None, gt=0)
    price: Price | None = None
    enable_thinking: bool | None = Field(default=None, strict=True)

    @model_validator(mode="after")
    def validate_options(self) -> "Route":
        if self.enable_thinking is not None and self.provider != "nim":
            raise ValueError("enable_thinking requires a compatible nim route")
        if self.build_free and (self.provider != "nim" or self.model != BUILD_MODEL):
            raise ValueError("Unsupported NVIDIA Build free-tier route")
        return self

    @property
    def build_free(self) -> bool:
        return self.price is not None and self.price.tier == "nvidia_build_free"

    def check_endpoint(self, nim_base_url: str) -> None:
        if self.build_free and nim_base_url != BUILD_ENDPOINT:
            raise ValueError("NVIDIA Build free tier requires the approved endpoint")
