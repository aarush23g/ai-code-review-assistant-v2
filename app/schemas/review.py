from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.config import Category


class ReviewableFile(BaseModel):
    previous_filename: str | None = None
    filename: str
    status: str
    additions: int = 0
    deletions: int = 0
    changes: int = 0
    patch: str
    blob_url: str | None = None
    raw_url: str | None = None


class ReviewChunk(BaseModel):
    changed_lines: list[int] = Field(default_factory=list)
    chunk_id: str = Field(...)
    filename: str = Field(...)
    chunk_index: int = Field(...)
    total_chunks: int = Field(...)
    patch: str = Field(...)
    additions: int = Field(default=0)
    deletions: int = Field(default=0)
    changes: int = Field(default=0)
    status: str = Field(...)
    blob_url: str | None = None
    raw_url: str | None = None


# Provider output bounds. Reject oversized values rather than clipping them.
OutputText = Annotated[str, Field(max_length=32768)]
MAX_ITEMS = 1024


class TopIssue(BaseModel):
    severity: OutputText
    title: OutputText
    explanation: OutputText
    filename: OutputText | None = None
    confidence: float


class PRSummaryReview(BaseModel):
    summary: OutputText
    top_issues: list[TopIssue] = Field(max_length=MAX_ITEMS)
    risky_files: list[OutputText] = Field(max_length=MAX_ITEMS)
    suggested_tests: list[OutputText] = Field(max_length=MAX_ITEMS)


class InlineReviewFinding(BaseModel):
    category: OutputText = "correctness"
    evidence: OutputText | None = None
    suggested_improvement: OutputText = ""
    severity: OutputText
    title: OutputText
    explanation: OutputText
    filename: OutputText
    line: int = Field(strict=True)
    confidence: float


class ContractFinding(InlineReviewFinding):
    """Canonical provider contract for the opt-in compact inline prompt."""

    model_config = ConfigDict(extra="forbid")
    category: Category
    severity: Literal["low", "medium", "high"]
    explanation: str = Field(..., max_length=32768, pattern=r"\S")
    evidence: str = Field(..., max_length=32768, pattern=r"\S")
    suggested_improvement: str = Field(..., max_length=32768, pattern=r"\S")
    title: str = Field(..., max_length=32768, pattern=r"\S")
    confidence: float = Field(ge=0, le=1)
    line: int = Field(strict=True, ge=1)


class ReviewFinding(InlineReviewFinding):
    finding_id: str
    review_id: str
    start_line: int = Field(gt=0)
    end_line: int = Field(gt=0)
    evidence: str
    source_model: str
    provider: str = "unknown"
    prompt_version: str = "legacy"
    confidence_kind: str = "model_estimate"
    severity: Literal["low", "medium", "high"]
    confidence: float = Field(ge=0, le=1)


class InlineReviewResult(BaseModel):
    findings: list[InlineReviewFinding]


class ReviewExecutionResult(BaseModel):
    status: Literal["completed", "partial", "failed", "skipped"]
    reason: str
    strategy: str
    review: dict | None = None
    usage: dict | None = None
    model: str | None = None
