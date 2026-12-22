"""Render the existing chunk map for an inline prompt, never for validation."""

from typing import Any

from app.ai.providers import AIError

ROW_RULES = (
    "In review_chunk.rows, only objects with line and text mark added RIGHT lines. "
    "Other rows are raw diff context, removals or metadata, never targets. "
    "Choose the specific faulty statement, not a nearby correct condition. "
    "Copy its integer line and its single text string as evidence, including "
    "indentation. Never count rows, join lines, or copy evidence from support. "
    "Do not target blank lines. Omit uncertain findings."
)


def number_chunk(chunk: dict[str, Any]) -> dict[str, Any]:
    """Use the chunker's full-file coordinates, including blank additions."""
    patch = chunk.get("patch")
    lines = chunk.get("changed_lines")
    if not isinstance(patch, str) or not isinstance(lines, list):
        raise AIError("invalid_line_map")
    if not lines or any(type(n) is not int or n < 1 for n in lines):
        raise AIError("invalid_line_map")
    if lines != sorted(set(lines)):
        raise AIError("invalid_line_map")
    rows: list[dict[str, Any]] = []
    index = 0
    for raw in patch.removesuffix("\n").split("\n"):
        raw = raw.removesuffix("\r")
        if raw.startswith("+"):
            if index >= len(lines):
                raise AIError("invalid_line_map")
            rows.append({"line": lines[index], "text": raw[1:]})
            index += 1
        else:
            rows.append({"diff": raw})
    if index != len(lines):
        raise AIError("invalid_line_map")
    result = dict(chunk)
    del result["patch"], result["changed_lines"]
    result["rows"] = rows
    return result
