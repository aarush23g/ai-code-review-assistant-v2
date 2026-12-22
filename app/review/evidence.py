"""Classify inline evidence without retaining model text or changing coordinates."""

from dataclasses import dataclass
from typing import Any

from app.review.line_mapper import added_rows
from app.review.preview import identity
from app.schemas.review import InlineReviewFinding


@dataclass
class EvidenceIndex:
    lines: dict[int, str]
    locations: dict[str, list[int]]
    removed: set[str]
    context: set[str]

    @classmethod
    def from_patch(cls, patch: str) -> "EvidenceIndex":
        rows = patch.split("\n")
        lines = {
            n: rows[i][1:].removesuffix("\r") for i, n in added_rows(patch).items()
        }
        locations: dict[str, list[int]] = {}
        for number, text in lines.items():
            if text.strip():
                locations.setdefault(text.strip(), []).append(number)
        return cls(
            lines,
            locations,
            {row[1:].strip() for row in rows if row.startswith("-")},
            {row[1:].strip() for row in rows if row.startswith(" ")},
        )

    def diagnose(
        self, item: InlineReviewFinding, chunk_id: str, ordinal: int, in_chunk: bool
    ) -> dict[str, Any]:
        actual = self.lines.get(item.line)
        quote = (item.evidence or "").strip()
        matches = self.locations.get(quote, [])
        resolved = None
        if item.evidence is None:
            kind = "omitted"
        elif not quote:
            kind = "blank"
        elif item.line in matches:
            kind = "exact" if actual == item.evidence else "outer_whitespace"
            resolved = item.line
        elif len(matches) > 1:
            kind = "ambiguous"
        elif matches:
            kind = "different_line"
            resolved = matches[0]
        elif quote in self.removed:
            kind = "removed_line"
        elif quote in self.context:
            kind = "context_line"
        elif quote.startswith("+") and quote[1:].strip() in self.locations:
            kind = "diff_marker"
        elif quote.startswith("```"):
            kind = "code_fence"
        elif "\n" in quote or "\r" in quote:
            kind = "multiline"
        else:
            kind = "no_match"
        return dict(
            candidate_id=identity(chunk_id, ordinal),
            chunk_id=chunk_id,
            requested_line=item.line,
            resolved_line=resolved,
            target_added=actual is not None,
            target_blank=actual is not None and not actual.strip(),
            in_chunk=in_chunk,
            evidence_match=kind,
            matching_locations=len(matches),
        )


def reject(
    context: dict[str, Any], diagnostic: dict[str, Any], category: str, stage: str
) -> None:
    context.setdefault("rejections", []).append(category)
    context.setdefault("rejection_details", []).append(
        dict(diagnostic, category=category, stage=stage)
    )
