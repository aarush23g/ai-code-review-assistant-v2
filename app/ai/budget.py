import json
from dataclasses import dataclass

from app.ai.providers import AIError

SEPARATOR = "\n\nINPUT:\n"


@dataclass
class Budget:
    prompt: str
    input_bound: int
    removed: list[str]
    files: set[str]


def bound(system: str, user: str) -> int:
    # Reserve framing overhead and allow up to one token per UTF-8 byte.
    return len(system.encode()) + len(user.encode()) + 128


def fit(system: str, user: str, limit: int, reserve: int) -> Budget:
    prefix, sep, body = user.partition(SEPARATOR)
    data = json.loads(body) if sep else {}
    chunks = (
        data.get("review_chunks", [])
        if "review_chunks" in data
        else [data["review_chunk"]] if "review_chunk" in data else []
    )
    removed: list[str] = []
    while True:
        prompt = (
            prefix + sep + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            if sep
            else user
        )
        size = bound(system, prompt)
        if size + reserve <= limit:
            return Budget(prompt, size, removed, {c["filename"] for c in chunks})
        pr = data.get("pull_request", {})
        if pr.get("body"):
            pr["body"] = None
            removed.append("description")
        elif any(c.get("support") for c in chunks):
            largest = max(chunks, key=lambda c: len(c.get("support", [])))
            largest["support"].pop()
            removed.append("support")
        elif any("context" in c for c in chunks):
            next(c for c in reversed(chunks) if "context" in c).pop("context")
            removed.append("context")
        elif len(chunks) > 1:
            chunks.pop()
            data["review_scope"]["selected_chunk_count"] = len(chunks)
            removed.append("summary_chunk")
        else:
            raise AIError("context_limit")
