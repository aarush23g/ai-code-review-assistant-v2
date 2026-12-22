"""Local tests for the same 13-line diff as the shipping regression."""

import json
import os
import unittest
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

from app.ai.budget import SEPARATOR
from app.ai.config import Route
from app.ai.providers import AIError, Response
from app.review.chunker import build_review_chunks
from app.review.llm_reviewer import LLMReviewer
from app.review.numbered import number_chunk
from app.schemas.review import ReviewableFile
from app.services.review_service import ReviewService

DIFF = '''@@ -0,0 +1,13 @@
+def calculate_shipping(order_amount: int) -> int:
+    """Return shipping cost for a non-negative order amount.
+
+    Orders of 500 or more qualify for free shipping.
+    Smaller orders incur a shipping charge of 50.
+    """
+    if order_amount < 0:
+        raise ValueError("Order amount cannot be negative")
+
+    if order_amount >= 500:
+        return 50
+
+    return 50'''


def fixture(diff: str = DIFF) -> ReviewableFile:
    return ReviewableFile(filename="shipping.py", status="added", patch=diff)


class NumberedTests(unittest.TestCase):
    def test_map(self) -> None:
        chunk = build_review_chunks([fixture()])[0].model_dump()
        result = number_chunk(chunk)
        self.assertEqual(chunk["patch"], DIFF)
        self.assertNotIn("patch", result)
        self.assertNotIn("changed_lines", result)
        rows = {r["line"]: r["text"] for r in result["rows"] if "line" in r}
        self.assertEqual(list(rows), list(range(1, 14)))
        self.assertEqual(rows[9], "")
        self.assertEqual(rows[11], "        return 50")
        self.assertEqual(rows[13], "    return 50")

    def test_multiple_hunks_and_crlf(self) -> None:
        diff = "@@ -2 +2 @@\r\n-old\r\n+new\r\n@@ -61 +61 @@\r\n-t\r\n+++x"
        chunk = build_review_chunks([fixture(diff)])[0].model_dump()
        rows = number_chunk(chunk)["rows"]
        self.assertEqual(rows[1], {"diff": "-old"})
        self.assertEqual(rows[2], {"line": 2, "text": "new"})
        self.assertEqual(rows[-1], {"line": 61, "text": "++x"})

    def test_mid_hunk(self) -> None:
        chunks = build_review_chunks([fixture()], max_chunk_chars=50)
        chunk = next(c for c in chunks if 11 in c.changed_lines)
        self.assertNotIn("@@", chunk.patch)
        rows = number_chunk(chunk.model_dump())["rows"]
        self.assertIn({"line": 11, "text": "        return 50"}, rows)

    def test_bad_mapping(self) -> None:
        for bad in [[], [1], [1, 1], [2, 1], [False, 2], [1, 2, 3]]:
            with self.assertRaises(AIError):
                number_chunk({"patch": "+a\n+b", "changed_lines": bad})


class NumberedServiceTests(unittest.IsolatedAsyncioTestCase):
    async def simulate(self, line: int, enabled: bool = True) -> tuple:
        file = fixture()
        context = {
            "pull_request": {"number": 2},
            "reviewable_files": [file.model_dump()],
            "review_chunks": [c.model_dump() for c in build_review_chunks([file])],
        }
        item = dict(
            line=line,
            filename=file.filename,
            evidence="        return 50",
            explanation="The qualifying branch charges 50.",
            title="Incorrect shipping charge",
            severity="high",
            confidence=0.95,
            category="correctness",
            suggested_improvement="Return zero instead.",
        )
        settings = SimpleNamespace(
            ai_routes=[Route(model="fixture", provider="nim")],
            ai_prompt_version="quality-2.3",
            ai_categories=["correctness"],
            ai_instructions="",
            ai_manual_model=None,
            ai_latency_ms=None,
            ai_cost_limit=None,
            ai_output_tokens=1500,
            ai_timeout_seconds=10,
            ai_fallback=False,
            ai_cache_entries=0,
            ai_cache_epoch="test",
            ai_cache_seconds=10,
            openai_base_url="",
            nim_base_url="",
            ollama_url="",
            max_inline_comments=5,
            min_inline_comment_confidence=0.8,
            max_review_chunks=3,
            min_inline_severity="medium",
            ai_similarity=0.9,
        )
        provider = MagicMock()
        provider.available.return_value = True
        provider.complete = AsyncMock(
            return_value=Response(
                provider="nim",
                model="fixture",
                content=json.dumps({"findings": [item]}),
            )
        )
        reviewer = LLMReviewer.__new__(LLMReviewer)
        reviewer.settings = cast(Any, settings)
        reviewer.providers = {"nim": provider}
        service = ReviewService.__new__(ReviewService)
        service.llm_reviewer = reviewer
        with patch.dict(os.environ, CODESAVER_NUMBERED_DIFF="1" if enabled else "0"):
            target = "app.services.review_service.get_settings"
            with patch(target, return_value=settings):
                findings = await service.generate_inline_review_findings(context)
        provider.complete.assert_awaited_once()

        await_args = provider.complete.await_args
        assert await_args is not None

        req = await_args.args[0]
        chunk = json.loads(req.user.split(SEPARATOR)[1])["review_chunk"]
        return findings, context, chunk, req.system

    async def test_correct_target(self) -> None:
        findings, ctx, chunk, system = await self.simulate(11)
        self.assertEqual([f["line"] for f in findings], [11])
        self.assertEqual(chunk["rows"][11]["text"], "        return 50")
        self.assertEqual(ctx["ai_events"][0]["input_format"], "numbered-v1")
        self.assertNotIn("changed_lines", system)

    async def test_wrong_targets(self) -> None:
        for line in (7, 8, 9, 13):
            findings, ctx, _, _ = await self.simulate(line)
            self.assertEqual(findings, [])
            self.assertEqual(ctx["inline_error"], "evidence_mismatch")

    async def test_off_by_default_format(self) -> None:
        findings, ctx, chunk, system = await self.simulate(11, False)
        self.assertEqual(len(findings), 1)
        self.assertEqual(chunk["patch"], DIFF)
        self.assertIn("changed_lines", system)
        self.assertNotIn("input_format", ctx["ai_events"][0])
