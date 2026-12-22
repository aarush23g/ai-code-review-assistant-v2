"""Verify an entire RIGHT-side quotation without moving its comment anchor."""

from app.review.line_mapper import added_rows


def matches_block(
    evidence: str,
    line: int,
    patch: str,
    chunk_patch: str,
    changed_lines: list[int],
) -> bool:
    """Require a literal contiguous block beginning at the requested addition."""
    quoted = evidence.replace("\r\n", "\n").removesuffix("\n").split("\n")
    if len(quoted) < 2 or not quoted[0].strip() or any("\r" in s for s in quoted):
        return False
    # A chunk can start in the middle of a hunk. Locate it by its first
    # numbered addition, never by searching for a similar code fragment.
    chunk = chunk_patch.removesuffix("\n").split("\n")
    additions = [i for i, row in enumerate(chunk) if row.startswith("+")]
    if not additions or len(additions) != len(changed_lines):
        return False
    if line not in changed_lines:
        return False
    mapping = added_rows(patch)
    offsets = {number: row for row, number in mapping.items()}
    start = offsets.get(changed_lines[0], -1) - additions[0]
    if start < 0 or patch.split("\n")[start : start + len(chunk)] != chunk:
        return False
    if [mapping.get(start + i) for i in additions] != changed_lines:
        return False
    anchor = additions[changed_lines.index(line)]
    rows = chunk[anchor : anchor + len(quoted)]
    # No removed rows, hunk boundaries, EOF markers or unseen continuations.
    if len(rows) != len(quoted) or any(not r.startswith(("+", " ")) for r in rows):
        return False
    return [row[1:].removesuffix("\r") for row in rows] == quoted
