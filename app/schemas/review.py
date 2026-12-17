from typing import Literal

from pydantic import BaseModel, Field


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


class TopIssue(BaseModel):
    severity: str
    title: str
    explanation: str
    filename: str | None = None
    confidence: float


class PRSummaryReview(BaseModel):
    summary: str
    top_issues: list[TopIssue]
    risky_files: list[str]
    suggested_tests: list[str]


class InlineReviewFinding(BaseModel):
    category: str = "correctness"
    evidence: str | None = None
    suggested_improvement: str = ""
    severity: str
    title: str
    explanation: str
    filename: str
    line: int = Field(strict=True)
    confidence: float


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
    status: str
    reason: str
    strategy: str
    review: dict | None = None
    usage: dict | None = None
    model: str | None = None
