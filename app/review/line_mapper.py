from __future__ import annotations

import re
from dataclasses import dataclass

HUNK_HEADER_RE = re.compile(
    r"^@@ -(?P<old_start>\d{1,9})(?:,(?P<old_count>\d{1,9}))? "
    r"\+(?P<new_start>\d{1,9})(?:,(?P<new_count>\d{1,9}))? @@"
)


@dataclass(frozen=True)
class FileChangedLines:
    filename: str
    changed_lines: set[int]


def added_rows(patch: str) -> dict[int, int]:
    """Map patch row offsets to RIGHT lines. Reject incomplete hunks as a unit."""
    rows: dict[int, int] = {}
    old_left = new_left = target = 0
    started = False
    for index, row in enumerate(patch.split("\n")):
        row = row.removesuffix("\r")
        match = HUNK_HEADER_RE.match(row)
        if match:
            if old_left or new_left:
                return {}
            start = int(match["new_start"])
            if started and start < target:
                return {}
            started = True
            target = start
            old_left = int(match["old_count"] or 1)
            new_left = int(match["new_count"] or 1)
            if new_left and not target:
                return {}
        elif not started or row == r"\ No newline at end of file":
            continue
        elif row.startswith(("+", " ", "-")):
            if row.startswith("+"):
                rows[index] = target
            if not row.startswith("-"):
                target += 1
                new_left -= 1
            if not row.startswith("+"):
                old_left -= 1
            if min(old_left, new_left) < 0:
                return {}
        elif row or old_left or new_left:
            return {}
    return {} if old_left or new_left else rows


def extract_added_lines_from_patch(patch: str) -> set[int]:
    return set(added_rows(patch).values())


def build_changed_line_map(reviewable_files: list[dict]) -> dict[str, set[int]]:
    line_map: dict[str, set[int]] = {}

    for file in reviewable_files:
        filename = file["filename"]
        patch = file.get("patch") or ""
        line_map[filename] = extract_added_lines_from_patch(patch)

    return line_map


def is_valid_inline_finding_line(
    filename: str,
    line: int,
    changed_line_map: dict[str, set[int]],
) -> bool:
    return line in changed_line_map.get(filename, set())
