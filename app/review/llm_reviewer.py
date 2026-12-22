from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from functools import partial
from hashlib import sha256
from time import perf_counter
from typing import Any

import httpx
from openai import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    PermissionDeniedError,
    RateLimitError,
)

from app.ai.budget import Budget, fit
from app.ai.cache import ResponseCache, cache
from app.ai.config import Route
from app.ai.metrics import cost
from app.ai.providers import AIError, Chat, Provider, Request, Usage, registry
from app.ai.validation import parse, summary_warnings
from app.core.config import Settings, get_settings
from app.review.prompt_builder import (
    COMPACT_VERSION,
    PROMPT_VERSION,
    instructions,
    structured_input,
)
from app.storage.redis_client import SharedCache


class LLMReviewer:
    def __init__(
        self,
        settings: Settings | None = None,
        providers: dict[str, Provider] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.model = self.settings.openai_model
        chat = Chat(
            "openai", self.settings.openai_api_key, self.settings.openai_base_url
        )
        self.client = chat.client
        self.providers = (
            registry(self.settings, chat) if providers is None else providers
        )

    def routes(
        self, system: str, user: str, languages: set[str]
    ) -> list[tuple[Route, Budget, str]]:
        s = self.settings
        routes = s.ai_routes or [Route(provider="openai", model=self.model)]
        choices = []
        reason = "no_available_route"
        for index, route in enumerate(routes):
            if s.ai_manual_model and s.ai_manual_model != route.model:
                continue
            provider = self.providers.get(route.provider)
            if not provider or not provider.available():
                continue
            if not s.ai_manual_model:
                if route.languages and not languages.intersection(route.languages):
                    continue
                if len(user.encode()) < route.min_bytes:
                    continue
            if s.ai_latency_ms is not None and (
                route.expected_ms is None or route.expected_ms > s.ai_latency_ms
            ):
                reason = "latency_limit"
                continue
            try:
                budget = fit(system, user, route.context, s.ai_output_tokens)
            except AIError:
                reason = "context_limit"
                continue
            if s.ai_cost_limit is not None:
                upper = cost(
                    route.price,
                    Usage(
                        prompt_tokens=budget.input_bound,
                        completion_tokens=s.ai_output_tokens,
                        total_tokens=budget.input_bound + s.ai_output_tokens,
                    ),
                )
                if (
                    upper is None
                    or upper > s.ai_cost_limit
                    or not route.price
                    or route.price.currency != s.ai_currency
                ):
                    reason = "price_limit"
                    continue
            why = (
                "manual"
                if s.ai_manual_model
                else f"rule {index+1}, languages={sorted(languages)}, bytes={len(user.encode())}, window={route.context}, removed={len(budget.removed)}"
            )
            choices.append((route, budget, why))
        if not choices:
            raise AIError(reason)
        # Prefer full scope, then configured order. Manual selection never changes model.
        return sorted(choices, key=lambda choice: len(choice[1].removed))

    async def _generate(
        self,
        system_prompt: str,
        user_prompt: str,
        inline: bool,
        *,
        numbered: bool = False,
        repository: str = "",
        languages: set[str] | None = None,
        scope: str = "",
        events: list[dict[str, Any]] | None = None,
        bypass: bool = False,
        cache_writes: list[Callable[[], None]] | None = None,
    ) -> dict[str, Any]:
        s = self.settings
        events = [] if events is None else events
        version = s.ai_prompt_version or PROMPT_VERSION
        numbered = numbered and inline and version == COMPACT_VERSION
        if version in (PROMPT_VERSION, COMPACT_VERSION):
            user_prompt = structured_input(
                user_prompt, inline, version, numbered=numbered
            )
        system = instructions(
            system_prompt,
            languages or set(),
            list(s.ai_categories),
            s.ai_instructions,
            version,
            numbered=numbered,
        )
        try:
            choices = self.routes(system, user_prompt, languages or set())
        except AIError as exc:
            events.append(
                dict(
                    kind="inline" if inline else "summary",
                    called=False,
                    cache="off",
                    error=str(exc),
                    prompt_version=version,
                    duration_ms=0,
                )
            )
            raise
        attempts = (
            choices[:2] if s.ai_fallback and not s.ai_manual_model else choices[:1]
        )
        for index, (route, budget, why) in enumerate(attempts):
            req = Request(
                model=route.model,
                enable_thinking=route.enable_thinking,
                system=system,
                user=budget.prompt,
                max_output=s.ai_output_tokens,
                temperature=0.1 if inline else 0.2,
            )
            enabled = bool(repository and s.ai_cache_entries and not bypass)
            key = sha256(
                json.dumps(
                    [
                        repository,
                        scope,
                        route.provider,
                        req.model_dump(exclude_none=True),
                        version,
                        s.ai_cache_epoch,
                        s.openai_base_url,
                        s.nim_base_url,
                        s.ollama_url,
                        s.ai_cache_seconds,
                    ],
                    sort_keys=True,
                ).encode()
            ).hexdigest()
            backend: SharedCache | ResponseCache = (
                SharedCache(s.redis_url) if enabled and s.shared_cache else cache
            )
            response = await asyncio.to_thread(backend.get, key) if enabled else None
            event: dict[str, Any] = dict(
                kind="inline" if inline else "summary",
                provider=route.provider,
                model=route.model,
                requested_model=route.model,
                enable_thinking=req.enable_thinking,
                prompt_version=version,
                route=("fallback: " if index else "") + why,
                removed=budget.removed,
                input_bound=budget.input_bound,
                output_reserved=req.max_output,
                called=response is None,
                cache="hit" if response else "miss" if enabled else "off",
                price=route.price.model_dump(mode="json") if route.price else None,
            )
            if numbered:
                event["input_format"] = "numbered-v1"
            events.append(event)
            start = perf_counter()
            try:
                if response is None:
                    async with asyncio.timeout(s.ai_timeout_seconds):
                        response = await self.providers[route.provider].complete(req)
                if response.provider != route.provider or not response.model.strip():
                    raise AIError("invalid_provider_metadata")
                usage = response.usage if event["called"] else None
                event.update(
                    model=response.model,
                    finish_reason=response.finish_reason,
                    usage=usage.model_dump() if usage else None,
                    usage_source=(
                        "reported"
                        if usage
                        else "unavailable" if event["called"] else "cache"
                    ),
                    cost=cost(route.price, usage),
                )
                if not usage and event["called"]:
                    event["estimated_tokens"] = {
                        "input": (len(system.encode()) + len(req.user.encode()) + 3)
                        // 4,
                        "output": (len(response.content.encode()) + 3) // 4,
                    }
                event["validation"] = {}
                value, rejected = parse(
                    response,
                    inline,
                    budget.files,
                    list(s.ai_categories),
                    event["validation"],
                    canonical=version == COMPACT_VERSION,
                )
                event["rejected"] = rejected
                if not inline:
                    event["consistency_warnings"] = summary_warnings(value, req.user)
                if enabled and event["called"] and not rejected:
                    # Keep only validated output. Never store prompts, headers or extra provider fields.
                    safe = response.model_copy(
                        update={"content": value.model_dump_json(), "usage": None}
                    )
                    write = partial(
                        backend.put, key, safe, s.ai_cache_seconds, s.ai_cache_entries
                    )
                    if cache_writes is None:
                        await asyncio.to_thread(write)
                    else:
                        cache_writes.append(write)
                return {
                    "result" if inline else "review": value,
                    "usage": event["usage"],
                    "model": response.model,
                    "provider": route.provider,
                    "prompt_version": version,
                    "rejected": rejected,
                }
            except AIError as exc:
                event["error"] = str(exc)
            except (TimeoutError, httpx.TimeoutException, APITimeoutError):
                event["error"] = "timeout"
            except (AuthenticationError, PermissionDeniedError):
                event["error"] = "provider_authentication"
            except (APIConnectionError, httpx.RequestError):
                event["error"] = "provider_connection"
            except httpx.HTTPStatusError as exc:
                event["error"] = (
                    "provider_authentication"
                    if exc.response.status_code in (401, 403)
                    else (
                        "provider_rate_limit"
                        if exc.response.status_code == 429
                        else "provider_failure"
                    )
                )
            except RateLimitError:
                event["error"] = "provider_rate_limit"
            except BadRequestError as exc:
                event["error"] = (
                    "unsupported_response_format"
                    if exc.param == "response_format"
                    else "provider_bad_request"
                )
            except Exception:
                event["error"] = "provider_failure"
            finally:
                event["duration_ms"] = round((perf_counter() - start) * 1000, 3)
        raise AIError(events[-1]["error"])

    async def generate_pr_summary_review(
        self, system_prompt: str, user_prompt: str, **options: Any
    ) -> dict[str, Any]:
        return await self._generate(system_prompt, user_prompt, False, **options)

    async def generate_inline_findings(
        self, system_prompt: str, user_prompt: str, **options: Any
    ) -> dict[str, Any]:
        return await self._generate(system_prompt, user_prompt, True, **options)
