from typing import Any, Protocol

import httpx
from openai import AsyncOpenAI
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


class Usage(BaseModel):
    prompt_tokens: int = Field(ge=0, strict=True)
    completion_tokens: int = Field(ge=0, strict=True)
    total_tokens: int = Field(ge=0, strict=True)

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


class Provider(Protocol):
    def available(self) -> bool: ...
    async def complete(self, request: Request) -> Response: ...


def configured(key: str) -> bool:
    return bool(key.strip()) and key.strip() != "replace_me"


class Chat:
    def __init__(self, name: str, key: str, url: str | None):
        self.name = name
        self.enabled = configured(key)
        self.client = AsyncOpenAI(
            api_key=key or "replace_me", base_url=url or None, max_retries=0
        )

    def available(self) -> bool:
        return self.enabled

    async def complete(self, request: Request) -> Response:
        result = await self.client.chat.completions.create(
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_output,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
        )
        if not result.choices:
            raise AIError("empty_response")
        choice = result.choices[0]
        usage = getattr(result, "usage", None)
        return Response(
            provider=self.name,
            model=getattr(result, "model", request.model),
            content=choice.message.content or "",
            partial=getattr(choice, "finish_reason", "stop") != "stop",
            usage=Usage.model_validate(usage, from_attributes=True) if usage else None,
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
        )


def registry(settings: Settings, chat: Chat) -> dict[str, Provider]:
    providers: dict[str, Provider] = {"openai": chat}
    if configured(settings.nim_api_key) and settings.nim_base_url.strip():
        providers["nim"] = Chat("nim", settings.nim_api_key, settings.nim_base_url)
    if configured(settings.anthropic_api_key):
        providers["anthropic"] = Native(
            "anthropic",
            settings.anthropic_api_key,
            "https://api.anthropic.com/v1/messages",
        )
    if settings.ollama_url:
        providers["ollama"] = Native("ollama", "", settings.ollama_url)
    return providers
