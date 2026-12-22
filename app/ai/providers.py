from typing import Any, Protocol

import httpx
from openai import DEFAULT_TIMEOUT, AsyncOpenAI
from pydantic import BaseModel, Field, model_validator

from app.core.config import Settings


class AIError(Exception):
    """Only fixed reason codes may reach logs or previews."""


class Request(BaseModel):
    model: str = Field(min_length=1)
    system: str = Field(min_length=1)
    user: str = Field(min_length=1)
    max_output: int = Field(gt=0)
    temperature: float
    enable_thinking: bool | None = Field(default=None, strict=True)


class Usage(BaseModel):
    prompt_tokens: int = Field(ge=0, strict=True)
    completion_tokens: int = Field(ge=0, strict=True)
    total_tokens: int = Field(ge=0, strict=True)
    reasoning_tokens: int | None = Field(default=None, ge=0, strict=True)

    @classmethod
    def from_chat(cls, usage: Any) -> "Usage | None":
        if not usage:
            return None
        counts = cls.model_validate(usage, from_attributes=True)
        details = (
            usage.get("completion_tokens_details")
            if isinstance(usage, dict)
            else getattr(usage, "completion_tokens_details", None)
        )
        reasoning = (
            details.get("reasoning_tokens")
            if isinstance(details, dict)
            else getattr(details, "reasoning_tokens", None)
        )
        if type(reasoning) is int and reasoning >= 0:
            return counts.model_copy(update={"reasoning_tokens": reasoning})
        return counts

    @model_validator(mode="after")
    def consistent(self):
        if self.total_tokens != self.prompt_tokens + self.completion_tokens:
            raise ValueError("inconsistent_usage")
        return self


class Response(BaseModel):
    content: str
    model: str = Field(min_length=1)
    provider: str = Field(min_length=1)
    usage: Usage | None = None
    partial: bool = False
    finish_reason: str | None = None
    empty_choices: bool = False
    unsupported_content: bool = False


class Provider(Protocol):
    def available(self) -> bool: ...
    async def complete(self, request: Request) -> Response: ...


def configured(key: str) -> bool:
    return bool(key.strip()) and key.strip() != "replace_me"


class Chat:
    def __init__(
        self, name: str, key: str, url: str | None, *, restrict_redirects: bool = False
    ):
        self.name = name
        self.enabled = configured(key)
        self.client = AsyncOpenAI(
            api_key=key or "replace_me",
            base_url=url or None,
            max_retries=0,
            http_client=(
                httpx.AsyncClient(follow_redirects=False, timeout=DEFAULT_TIMEOUT)
                if restrict_redirects
                else None
            ),
        )

    def available(self) -> bool:
        return self.enabled

    async def complete(self, request: Request) -> Response:
        options: dict[str, Any] = {}
        if self.name == "nim" and request.enable_thinking is not None:
            options["extra_body"] = {
                "chat_template_kwargs": {"enable_thinking": request.enable_thinking}
            }
        result = await self.client.chat.completions.create(
            **options,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_output,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
        )
        choice = result.choices[0] if result.choices else None
        # Account for returned usage before validation rejects a failed generation.
        reason = getattr(choice, "finish_reason", None)
        content = getattr(getattr(choice, "message", None), "content", None)
        return Response(
            provider=self.name,
            model=getattr(result, "model", request.model),
            content=content if isinstance(content, str) else "",
            unsupported_content=content is not None and not isinstance(content, str),
            partial=getattr(choice, "finish_reason", "stop") != "stop",
            finish_reason=reason,
            empty_choices=choice is None,
            usage=Usage.from_chat(getattr(result, "usage", None)),
        )


class Native:
    def __init__(self, name: str, key: str, url: str):
        self.name, self.key, self.url = name, key, url

    def available(self) -> bool:
        return bool(self.url) and (self.name == "ollama" or configured(self.key))

    async def complete(self, request: Request) -> Response:
        headers = {}
        payload: dict[str, Any] = {
            "model": request.model,
            "messages": [{"role": "user", "content": request.user}],
        }
        if self.name == "anthropic":
            headers = {"x-api-key": self.key, "anthropic-version": "2023-06-01"}
            payload.update(
                system=request.system,
                max_tokens=request.max_output,
                temperature=request.temperature,
            )
        else:
            payload["messages"].insert(0, {"role": "system", "content": request.system})
            payload.update(
                stream=False,
                format="json",
                options={
                    "num_predict": request.max_output,
                    "temperature": request.temperature,
                },
            )
        async with httpx.AsyncClient(
            timeout=None, follow_redirects=False, trust_env=self.name != "ollama"
        ) as client:
            response = await client.post(self.url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
        if self.name == "anthropic":
            text = "".join(x["text"] for x in data["content"] if x["type"] == "text")
            partial = data.get("stop_reason") not in {"end_turn", "stop_sequence"}
            usage = data.get("usage") or {}
            a, b = usage.get("input_tokens"), usage.get("output_tokens")
        else:
            text = data["message"]["content"]
            partial = not data.get("done") or data.get("done_reason", "stop") != "stop"
            a, b = data.get("prompt_eval_count"), data.get("eval_count")
        counts = (
            Usage(prompt_tokens=a, completion_tokens=b, total_tokens=a + b)
            if a is not None and b is not None
            else None
        )
        return Response(
            provider=self.name,
            model=data["model"],
            content=text,
            usage=counts,
            partial=partial,
            finish_reason=data.get(
                "stop_reason" if self.name == "anthropic" else "done_reason"
            ),
        )


def registry(settings: Settings, chat: Chat) -> dict[str, Provider]:
    providers: dict[str, Provider] = {"openai": chat}
    if configured(settings.nim_api_key) and settings.nim_base_url.strip():
        providers["nim"] = Chat(
            "nim",
            settings.nim_api_key,
            settings.nim_base_url,
            restrict_redirects=any(route.build_free for route in settings.ai_routes),
        )
    if configured(settings.anthropic_api_key):
        providers["anthropic"] = Native(
            "anthropic",
            settings.anthropic_api_key,
            "https://api.anthropic.com/v1/messages",
        )
    if settings.ollama_url:
        providers["ollama"] = Native("ollama", "", settings.ollama_url)
    return providers
