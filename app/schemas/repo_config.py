from typing import Literal

from pydantic import BaseModel, Field


class RepoReviewConfig(BaseModel):
    min_inline_severity: Literal["low", "medium", "high"] | None = None
    mode: str = Field(default="quick")
    min_inline_comment_confidence: float | None = Field(None, ge=0, le=1)
    max_inline_comments: int | None = Field(None, ge=0)
    ignored_paths: list[str] = Field(default_factory=list)
    summary_max_chunks: int | None = Field(None, gt=0)
