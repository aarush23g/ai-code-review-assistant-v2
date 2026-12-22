"""Offline tests for exact evidence blocks on the RIGHT side of a diff."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.ai.providers import Response
from app.ai.validation import parse
from app.review.anchored import matches_block
from app.review.chunker import build_review_chunks
from app.schemas.review import ReviewableFile
from app.services.review_service import ReviewService

FIRST = "    if amount > 1000:"
BODY = "        return amount * 0.9"
QUOTE = FIRST + "\n" + BODY
SECOND = "    if order_amount > 500:"
FREE = "        return 0"
SHIPPING = SECOND + "\n" + FREE
DIFF = (
    "@@ -6,2 +6,2 @@\n-    if amount >= 1000:\n"
    f"+{FIRST}\n {BODY}\n"
    f"@@ -14,0 +14,2 @@\n+{SECOND}\n+{FREE}\n"
)
LINES = [6, 14, 15]


class BlockTests(unittest.TestCase):
    def test_added_and_context(self) -> None:
        self.assertTrue(matches_block(QUOTE, 6, DIFF, DIFF, LINES))

    def test_two_additions(self) -> None:
        self.assertTrue(matches_block(SHIPPING, 14, DIFF, DIFF, LINES))

    def test_crlf(self) -> None:
        diff = DIFF.replace("\n", "\r\n")
        quote = QUOTE.replace("\n", "\r\n") + "\r\n"
        self.assertTrue(matches_block(quote, 6, diff, diff, LINES))

    def test_split_chunk(self) -> None:
        chunk = f"+{SECOND}\n+{FREE}\n"
        self.assertTrue(matches_block(SHIPPING, 14, DIFF, chunk, [14, 15]))
        self.assertFalse(matches_block(SHIPPING, 14, DIFF, f"+{SECOND}\n", [14]))

    def test_bad_coordinates(self) -> None:
        for target in [5, 7, 14, 15]:
            self.assertFalse(matches_block(QUOTE, target, DIFF, DIFF, LINES))

    def test_wrong_quotes(self) -> None:
        for text in [
            QUOTE + "\nextra",
            QUOTE.replace(">", ">="),
            FIRST + "\n" + FREE,
            FIRST + "\n" + BODY.strip(),
            "+" + QUOTE,
            "```\n" + QUOTE + "\n```",
            FIRST,
            "\n" + QUOTE,
        ]:
            self.assertFalse(matches_block(text, 6, DIFF, DIFF, LINES))

    def test_mismatched_chunk(self) -> None:
        forged = DIFF.replace("0.9", "0.8")
        self.assertFalse(matches_block(QUOTE, 6, DIFF, forged, LINES))
        self.assertFalse(matches_block(QUOTE, 6, DIFF, DIFF, [6, 15, 14]))

    def test_hunk_boundary(self) -> None:
        diff = "@@ -1,0 +1 @@\n+a\n@@ -2,0 +2 @@\n+b"
        self.assertFalse(matches_block("a\nb", 1, diff, diff, [1, 2]))

    def test_removed_and_incomplete(self) -> None:
        for diff in ["@@ -1 +1 @@\n+a\n-b", "@@ -1,0 +1,3 @@\n+a\n+b"]:
            self.assertFalse(matches_block("a\nb", 1, diff, diff, [1]))


class ServiceTests(unittest.IsolatedAsyncioTestCase):
    async def check_review(
        self, quotes: list[tuple[int, str, float]], version: str = "quality-2.3"
    ) -> tuple[list[dict], dict]:
        file = ReviewableFile(filename="discount.py", status="modified", patch=DIFF)
        context = {
            "pull_request": {"number": 1},
            "reviewable_files": [file.model_dump()],
            "review_chunks": [c.model_dump() for c in build_review_chunks([file])],
        }
        findings = [
            dict(
                filename=file.filename,
                line=line,
                evidence=text,
                confidence=score,
                title="Check equality",
                category="correctness",
                severity="medium",
                explanation="Equality is excluded.",
                suggested_improvement="Include the boundary.",
            )
            for line, text, score in quotes
        ]
        response = Response(
            content=json.dumps({"findings": findings}), provider="nim", model="fixture"
        )
        value, rejected = parse(
            response, True, {file.filename}, ["correctness"], canonical=True
        )
        mock = AsyncMock()
        mock.generate_inline_findings.return_value = {
            "result": value,
            "rejected": rejected,
            "prompt_version": version,
        }
        settings = SimpleNamespace(
            max_inline_comments=5,
            min_inline_comment_confidence=0.8,
            max_review_chunks=3,
            min_inline_severity="medium",
            openai_model="fixture",
            ai_similarity=0.9,
        )
        service = ReviewService.__new__(ReviewService)
        service.llm_reviewer = mock
        with patch("app.services.review_service.get_settings", return_value=settings):
            return await service.generate_inline_review_findings(context), context

    async def test_verified_anchors(self) -> None:
        items, ctx = await self.check_review([(6, QUOTE, 0.95), (14, SHIPPING, 0.9)])
        anchors = [(i["line"], i["evidence"]) for i in items]
        self.assertEqual(anchors, [(6, FIRST), (14, SECOND)])
        self.assertNotIn("inline_error", ctx)

    async def test_reject_fabricated(self) -> None:
        items, ctx = await self.check_review([(6, QUOTE + " + 1", 0.9)])
        self.assertFalse(items)
        self.assertEqual(ctx["inline_error"], "evidence_mismatch")

    async def test_legacy_unchanged(self) -> None:
        items, ctx = await self.check_review([(6, QUOTE, 0.95)], "quality-2.2")
        self.assertFalse(items)
        self.assertEqual(ctx["rejections"], ["evidence_mismatch"])

    async def test_threshold_unchanged(self) -> None:
        items, ctx = await self.check_review([(6, QUOTE, 0.2)])
        self.assertFalse(items)
        self.assertEqual(ctx["rejections"], ["below_confidence"])

    async def test_single_line(self) -> None:
        items, _ = await self.check_review([(6, FIRST, 0.95)])
        self.assertEqual(len(items), 1)
