import json

import pytest
from test_ai import ITEM, fake, reviewer

from app.ai.providers import Response
from app.review.chunker import build_review_chunks
from app.review.evidence import EvidenceIndex
from app.review.prompt_builder import (
    INLINE_FINDINGS_SYSTEM_PROMPT,
    LEGACY_PROMPT_VERSION,
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_inline_findings_prompt,
    instructions,
)
from app.schemas.review import InlineReviewFinding, ReviewableFile
from app.services.review_service import ReviewService
from evaluation.benchmark.__main__ import isolated, options, run

ROW = "    return total > limit"
PATCH = "\n".join(
    [
        "@@ -2,2 +2,3 @@ class EligibilityPolicy:",
        " def first(total, limit):",
        "-    return total >= limit",
        "+",
        "+" + ROW,
        "@@ -15,2 +16,3 @@",
        " def second(total, limit):",
        "-    return False",
        "+    limit = 10",
        "+" + ROW,
        r"\ No newline at end of file",
        "",
    ]
)


@pytest.mark.parametrize("eol", ["\n", "\r\n"])
@pytest.mark.asyncio
async def test_hunks_and_evidence(client, eol):
    patch = PATCH.replace("\n", eol)
    file = ReviewableFile(filename="a.py", status="modified", patch=patch)
    chunks = build_review_chunks([file], max_chunk_chars=len(patch.split("@@ -15")[0]))
    assert [c.changed_lines for c in chunks if c.changed_lines] == [[3, 4], [17, 18]]
    context = dict(
        repository="org/demo",
        pull_request=dict(number=7, head_sha="fixture"),
        reviewable_files=[file.model_dump()],
        review_chunks=[c.model_dump() for c in chunks],
    )

    def candidate(line, quote):
        return dict(ITEM, line=line, evidence=quote)

    attempts = [
        [
            candidate(4, ROW.strip() + "  "),
            candidate(3, ROW),
            candidate(4, "return total >= limit"),
            candidate(4, "+" + ROW),
            candidate(4, "```python\n" + ROW + "\n```"),
            candidate(4, "def first(total, limit):"),
            candidate(18, ROW),
            candidate(4, "return total>limit"),
            candidate(4, ROW + "\nreturn False"),
            candidate(4, "unrelated statement"),
        ],
        [candidate(18, ROW), candidate(18, "limit = 10"), candidate(17, ROW)],
    ]
    provider = fake()
    provider.complete.side_effect = [
        Response(provider="test", model="v1", content=json.dumps(dict(findings=a)))
        for a in attempts
    ]
    service = ReviewService(llm_reviewer=reviewer(provider))
    output = await service.generate_inline_review_findings(context)
    assert [(f["line"], f["evidence"]) for f in output] == [(4, ROW), (18, ROW)]
    assert provider.complete.await_count == 2
    details = context["rejection_details"]
    assert [d["evidence_match"] for d in details] == [
        "ambiguous",
        "removed_line",
        "diff_marker",
        "code_fence",
        "context_line",
        "exact",
        "no_match",
        "multiline",
        "no_match",
        "different_line",
        "ambiguous",
    ]
    assert details[0]["target_blank"] and details[0]["matching_locations"] == 2
    assert details[0]["resolved_line"] is None
    assert details[5]["target_added"] and not details[5]["in_chunk"]
    assert details[9]["resolved_line"] == 17 and details[9]["requested_line"] == 18
    assert len({d["chunk_id"] for d in details}) == 2
    assert ROW not in json.dumps(details)


def test_operator_and_whitespace():
    index = EvidenceIndex.from_patch("@@ -0,0 +1 @@\n++value")
    item = InlineReviewFinding.model_validate(dict(ITEM, evidence="+value"))
    assert index.diagnose(item, "chunk", 0, True)["evidence_match"] == "exact"
    assert index.lines[1] == "+value"


@pytest.mark.asyncio
async def test_prompt_versions_and_boundaries(tmp_path):
    rules = instructions(SYSTEM_PROMPT, set(), [], "")
    for term in (
        "below",
        "at equality",
        "above",
        "pays more or less",
        "expected results",
        "Reconcile tests",
        "Never infer a currency",
    ):
        assert term in rules
    inline = instructions(INLINE_FINDINGS_SYSTEM_PROMPT, set(), [], "")
    assert (
        "dropping only the first diff marker" in inline
        and "counting blank additions" in inline
    )
    assert "500" not in rules and "1000" not in rules
    example = dict(
        filename="price.py",
        changed_lines=[2, 4],
        patch="@@ -1,4 +1,4 @@\n def discount(amount):\n-    return amount >= 1000\n+    return amount > 1000\n def fee(order_amount):\n-    return 0 if order_amount >= 500 else 50\n+    return 0 if order_amount > 500 else 50",
    )
    prompt = build_inline_findings_prompt(example)
    args = options().parse_args(
        [
            "--mode",
            "mock",
            "--run-id",
            "legacy",
            "--output",
            str(tmp_path),
            "--prompt-version",
            LEGACY_PROMPT_VERSION,
            "--dry-run",
        ]
    )
    plan = await run(args)
    assert plan["prompt_version"] == LEGACY_PROMPT_VERSION
    settings = isolated(plan["configurations"][0], plan)
    provider = fake(content='{"findings":[]}')
    model = reviewer(provider)
    for version in [settings.ai_prompt_version, PROMPT_VERSION]:
        model.settings.ai_prompt_version = version
        result = await model.generate_inline_findings(
            INLINE_FINDINGS_SYSTEM_PROMPT, prompt
        )
        request = provider.complete.await_args.args[0]
        assert result["prompt_version"] == version and version in request.system
        assert ("at equality" in request.system) == (version == PROMPT_VERSION)
        assert "amount >= 1000" in request.user and "order_amount > 500" in request.user
