"""Single-process CLI harness. Never install the scoped overrides in the API."""

import json
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from time import perf_counter
from typing import Any
from unittest.mock import patch

from app import worker
from app.ai.budget import SEPARATOR
from app.ai.providers import AIError, Request, Response
from app.ai.validation import parse
from app.api.routes import webhook
from app.core.config import Settings
from app.review import llm_reviewer, orchestrator, preview
from app.schemas.review import InlineReviewResult
from app.schemas.webhook import PullRequestWebhookPayload
from app.services import review_service
from app.storage.jobs import Queue
from evaluation.benchmark.corpus import digest, sources


def elapsed(start: float) -> float:
    return (perf_counter() - start) * 1000


class FrozenRepository:
    def __init__(self, data: dict, retrieval: bool):
        self.data = data
        self.files = sources(data)
        if retrieval:
            self.files.update(data["supporting_context"])

    async def get_pull_request(self, **kwargs: Any) -> dict:
        return dict(
            number=1,
            title="Review changes",
            state="open",
            html_url="https://example.invalid",
            head={"sha": digest(self.data)},
            base={"sha": "base"},
        )

    async def get_pull_request_files(self, **kwargs: Any) -> list:
        return [
            dict(
                filename=p,
                status="added",
                additions=len(text.splitlines()) - 1,
                patch=text,
            )
            for p, text in self.data["input_diff"].items()
        ]

    async def get_repository_file_content(
        self, owner: str, repo: str, path: str, ref: str, installation_id: int
    ) -> str | None:
        return self.files.get(path) if ref != "base" else None


class FixtureProvider:
    """Exercise the contract with a simple input-driven heuristic and duplicate."""

    def available(self) -> bool:
        return True

    async def complete(self, request: Request) -> Response:
        payload = json.loads(request.user.split(SEPARATOR, 1)[1])
        value: dict[str, Any] = dict(
            summary="Fixture review", top_issues=[], risky_files=[], suggested_tests=[]
        )
        if "review_chunk" in payload:
            chunk = payload["review_chunk"]
            findings = []
            for n, line in enumerate(chunk["patch"].splitlines()[1:], 1):
                if "/ len(" in line:
                    item = dict(
                        filename=chunk["filename"],
                        line=n,
                        title="Possible zero denominator",
                        confidence=0.97,
                        severity="high",
                        category="correctness",
                        evidence=line[1:],
                        explanation="An empty input has length zero.",
                        suggested_improvement="Handle empty input before division.",
                    )
                    findings.extend([item, item, dict(item, line=999)])
            value = {"findings": findings}
        return Response(provider="mock", model=request.model, content=json.dumps(value))


class Meter:
    def __init__(self, provider: Any, limit: int):
        self.limit = limit
        self.provider = provider
        self.ms = 0.0
        self.attempts = 0

    def available(self) -> bool:
        return self.provider.available()

    async def complete(self, request: Request) -> Response:
        if self.attempts >= self.limit:
            raise AIError("request_limit")
        self.attempts += 1
        start = perf_counter()
        try:
            return await self.provider.complete(request)
        finally:
            self.ms += elapsed(start)


def diagnostic(p: dict) -> dict:
    return {
        key: p.get(key)
        for key in ("filename", "line", "category", "title", "explanation", "evidence")
    }


def conventional(data: dict) -> dict:
    start = perf_counter()
    predictions = []
    for path, code in sources(data).items():
        if not path.endswith(".py"):
            return dict(status="skipped", error="unsupported_language")
        run = subprocess.run(
            [
                sys.executable,
                "-m",
                "ruff",
                "check",
                "--isolated",
                "--no-cache",
                "--select",
                "F401,F601,F841",
                "--output-format",
                "json",
                "--stdin-filename",
                path,
                "-",
            ],
            input=code,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if run.returncode not in (0, 1):
            return dict(status="failed", error="ruff_error")
        for issue in json.loads(run.stdout):
            line = issue["location"]["row"]
            predictions.append(
                dict(
                    filename=path,
                    line=line,
                    category="maintainability",
                    title=issue["code"],
                    explanation=issue["message"],
                    evidence=code.splitlines()[line - 1],
                )
            )
    return dict(status="success", predictions=predictions, total_ms=elapsed(start))


class InstrumentedReview(review_service.ReviewService):
    async def fetch_pull_request_context(
        self, repository_full_name: str, pull_number: int, installation_id: int
    ) -> dict[str, Any]:
        start = perf_counter()
        self.ctx = await super().fetch_pull_request_context(
            repository_full_name, pull_number, installation_id
        )
        self.retrieval_ms = elapsed(start)
        return self.ctx

    async def generate_inline_review_findings(
        self, pr_context: dict[str, Any]
    ) -> list[dict[str, Any]]:
        self.output = await super().generate_inline_review_findings(pr_context)
        return self.output


async def review(
    data: dict, config: dict, settings: Settings, folder: Path, provider: Any = None
) -> dict:
    """Run in a dedicated CLI process with one frozen case at a time."""
    retrieve = config["retrieval"]
    validate = config["validation"]
    if not retrieve:
        settings.ai_top_k = 0
    settings.review_metrics_db_path = str(folder / "runs.db")
    settings.review_output_dir = None
    repo = FrozenRepository(data, retrieve)
    model = llm_reviewer.LLMReviewer(settings)
    name = config["provider"]
    adapter = provider or (
        FixtureProvider() if name == "mock" else model.providers.get(name)
    )
    if not adapter or not adapter.available():
        raise ValueError("Provider unavailable")
    meter = Meter(adapter, 1 + len(data["input_diff"]))
    model.providers = {name: meter}
    raw: list[dict] = []
    validation_ms = 0.0

    def decode(
        response: Response, inline: bool, files: set[str], categories: list[str]
    ) -> tuple[Any, list[str]]:
        nonlocal validation_ms
        if not validate and inline:
            try:
                if response.partial:
                    raise AIError("incomplete_response")
                items = json.loads(response.content)["findings"]
                if not isinstance(items, list):
                    raise ValueError
                for p in items:
                    if (
                        not isinstance(p, dict)
                        or not all(
                            isinstance(p.get(k), str)
                            for k in ("filename", "category", "title", "explanation")
                        )
                        or type(p.get("line")) is not int
                        or (
                            p.get("evidence") is not None
                            and not isinstance(p["evidence"], str)
                        )
                    ):
                        raise ValueError
                    raw.append(diagnostic(p))
            except (TypeError, KeyError, ValueError):
                raise AIError("invalid_structure") from None
            return InlineReviewResult(findings=[]), []
        start = perf_counter()
        try:
            return parse(response, inline, files, categories)
        finally:
            validation_ms += elapsed(start)

    with ExitStack() as stack:
        for module in (worker, webhook, preview, review_service, orchestrator):
            stack.enter_context(patch.object(module, "get_settings", lambda: settings))
        stack.enter_context(patch.object(llm_reviewer, "parse", decode))
        if not retrieve:
            stack.enter_context(
                patch.object(review_service, "extract_context", lambda *_: {})
            )
            stack.enter_context(patch.object(review_service, "rank", lambda *_: []))
        if not config["dedup"]:
            stack.enter_context(
                patch.object(review_service, "duplicate", lambda *_: False)
            )
        service = InstrumentedReview(github_client=repo, llm_reviewer=model)  # type: ignore[arg-type]
        stack.enter_context(patch.object(webhook, "ReviewService", lambda: service))
        payload = PullRequestWebhookPayload.model_validate(
            {
                "action": "opened",
                "repository": {"full_name": "fixtures/quality"},
                "pull_request": {"number": 1},
                "installation": {"id": 1},
            }
        )
        timing: dict[str, Any] = {}
        start = perf_counter()
        if config["queue"]:
            queue = Queue(settings.storage)
            key = queue.submit(payload, digest(data).encode(), 1)
            submitted = perf_counter()

            async def measured(payload: PullRequestWebhookPayload) -> str:
                started = perf_counter()
                timing["queue_ms"] = (started - submitted) * 1000
                try:
                    return await webhook.process_background_review(payload)
                finally:
                    timing["worker_ms"] = elapsed(started)

            stack.enter_context(
                patch.object(worker, "process_background_review", measured)
            )
            if not await worker.once(queue):
                raise ValueError("job unavailable")
            status = queue.status(key, "fixtures/quality")
            if not status:
                raise ValueError("missing job")
            outcome = status["state"]
            timing.update(
                job_id=key,
                attempt=status["attempts"],
                end_to_end_ms=elapsed(start),
            )
        else:
            outcome = await webhook.process_background_review(payload)
        total = elapsed(start)
    ctx = getattr(service, "ctx", {})
    events = ctx.get("ai_events", [])
    for event in events:
        if event.get("price"):
            event["price"].pop("source", None)
    success = outcome == "completed"
    result = dict(
        status=(
            "success" if success else "skipped" if outcome == "skipped" else "failed"
        ),
        predictions=(
            [diagnostic(p) for p in getattr(service, "output", [])] if validate else raw
        ),
        requests=events,
        rejections=ctx.get("rejections", []),
        total_ms=total,
        retrieval_ms=getattr(service, "retrieval_ms", None),
        validation_ms=validation_ms,
        inference_ms=meter.ms if meter.attempts else None,
        review_id=preview.identity("fixtures/quality", 1, digest(data)),
        **timing,
    )
    if not success:
        result["error"] = next(
            (e["error"] for e in events if e.get("error")), "pipeline_" + outcome
        )
    return result
