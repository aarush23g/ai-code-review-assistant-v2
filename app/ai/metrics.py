from typing import Any

from app.ai.config import Price
from app.ai.providers import Usage


def cost(price: Price | None, usage: Usage | None) -> float | None:
    if not price or not usage:
        return None
    return (
        usage.prompt_tokens * price.input_per_million
        + usage.completion_tokens * price.output_per_million
    ) / 1_000_000


def reasoning_total(events: list[dict[str, Any]]) -> int | None:
    total: int | None = None
    for event in events:
        if not event.get("called", True):
            continue
        count = (event.get("usage") or {}).get("reasoning_tokens")
        if type(count) is not int or count < 0:
            return None
        total = (total or 0) + count
    return total


def aggregate(events: list[dict[str, Any]]) -> dict[str, Any]:
    calls = [e for e in events if e["called"]]
    currencies = {e["price"]["currency"] for e in calls if e.get("price")}
    priced = len(currencies) == 1 and all(e.get("cost") is not None for e in calls)
    totals = {
        key: (
            sum(e["usage"][key] for e in calls)
            if all(e.get("usage") for e in calls)
            else None
        )
        for key in ("prompt_tokens", "completion_tokens", "total_tokens")
    }
    totals["reasoning_tokens"] = reasoning_total(calls)
    return {
        "reported_tokens": sum(
            (e.get("usage") or {}).get("total_tokens", 0) for e in calls
        ),
        "calls": len(calls),
        "failed_requests": sum(bool(e.get("error")) for e in events),
        "cache_hits": sum(e["cache"] == "hit" for e in events),
        "cache_misses": sum(e["cache"] == "miss" for e in events),
        "usage": totals,
        "cost": sum(e["cost"] for e in calls) if priced else None,
        "currency": next(iter(currencies)) if priced else None,
        "requests": events,
    }
