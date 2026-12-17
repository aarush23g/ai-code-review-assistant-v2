from functools import lru_cache
from typing import Literal, get_args

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.ai.config import Category, Route


class Grant(BaseModel):
    user: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,64}$")
    digest: str = Field(pattern="^[0-9a-f]{64}$", repr=False)
    repositories: list[str]
    expires: int
    feedback: bool = False


class Settings(BaseSettings):
    dashboard_api_url: str = ""
    access_grants: list[Grant] = Field(default_factory=list, repr=False)
    app_name: str = "AI Code Review Assistant"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    github_webhook_secret: str = "replace_me"
    github_app_id: str = "replace_me"
    github_private_key_path: str = "replace_me"
    github_client_id: str = "replace_me"
    github_client_secret: str = "replace_me"

    openai_api_key: str = "replace_me"
    openai_base_url: str | None = None
    openai_model: str = "gpt-4.1-mini"
    nim_api_key: str = ""
    nim_base_url: str = "https://integrate.api.nvidia.com/v1"
    anthropic_api_key: str = ""
    ollama_url: str = ""
    ai_routes: list[Route] = []
    ai_manual_model: str | None = None
    ai_fallback: bool = False
    ai_timeout_seconds: float = Field(default=45, gt=0)
    ai_output_tokens: int = Field(default=1500, gt=0)
    ai_latency_ms: int | None = Field(default=None, gt=0)
    ai_cost_limit: float | None = Field(default=None, ge=0)
    ai_currency: str = "USD"
    ai_cache_entries: int = Field(default=0, ge=0)
    ai_cache_seconds: int = Field(default=300, gt=0)
    ai_cache_epoch: str = "1"
    ai_top_k: int = Field(default=4, ge=0, le=20)
    ai_related_files: int = Field(default=4, ge=0, le=20)
    ai_instructions: str = ""
    ai_categories: list[Category] = list(get_args(Category))
    ai_similarity: float = Field(default=0.85, ge=0, le=1)
    feedback_token: str = ""
    use_mock_llm: bool = False

    retention_days: int = Field(default=0, ge=0)
    requests_per_minute: int = Field(default=0, ge=0)
    durable_queue: bool = False
    job_attempts: int = Field(default=3, ge=1, le=3)
    job_timeout: int = Field(default=300, ge=1, le=3600)

    @property
    def production(self) -> bool:
        return self.app_env.lower() == "production"

    database_url: str = Field(default="", repr=False)

    @property
    def storage(self) -> str:
        if self.database_url or self.app_env.lower() == "production":
            if not self.database_url.startswith(("postgresql://", "postgres://")):
                raise ValueError("PostgreSQL required")
            return self.database_url
        return self.review_metrics_db_path

    shared_cache: bool = False
    redis_url: str = "redis://localhost:6379/0"
    review_metrics_db_path: str = "data/review_metrics.sqlite3"

    allowed_repositories: list[str] = []
    publish_reviews: bool = False
    review_output_dir: str | None = None
    min_inline_severity: Literal["low", "medium", "high"] = "low"
    max_patch_chars: int = Field(default=12000, gt=0)
    max_file_bytes: int = Field(default=250000, gt=0)
    max_review_files: int = Field(default=20, gt=0)

    max_review_chunks: int = Field(default=12, gt=0)
    large_pr_chunk_threshold: int = 20
    large_pr_file_threshold: int = 25
    max_inline_comments: int = Field(default=3, ge=0)
    min_inline_comment_confidence: float = 0.85
    default_review_mode: str = "quick"

    model_config = SettingsConfigDict(
        env_file=".env",
        hide_input_in_errors=True,
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    def allows(self, repository: str) -> bool:
        return repository.casefold() in {
            name.casefold() for name in self.allowed_repositories
        }

    def can_publish(self, repository: str) -> bool:
        return self.publish_reviews and self.allows(repository)

    @property
    def github_app_enabled(self) -> bool:
        return (
            self.github_app_id != "replace_me"
            and self.github_private_key_path != "replace_me"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
