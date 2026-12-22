import random
from collections import Counter
from math import ceil, sqrt
from statistics import mean, median, pstdev
from typing import Any, get_args

from app.ai.config import Category
from app.ai.metrics import reasoning_total
from evaluation.benchmark.corpus import sources


def ratio(n: float, d: int) -> float | None:
    return n / d if d else None


def wilson(n: int, d: int) -> list[float] | None:
    if not d:
        return None
    z = 1.96
    p = n / d
    center = p + z * z / (2 * d)
    width = z * sqrt(p * (1 - p) / d + z * z / (4 * d * d))
    return [
        max(0, (center - width) / (1 + z * z / d)),
        min(1, (center + width) / (1 + z * z / d)),
    ]


def match(inp: dict, label: dict, predictions: list[dict]) -> dict:
    files = sources(inp)
    expected = label["expected_findings"]
    used = set()
    seen = set()
    matches = []
    for p in predictions:
        path, line = p["filename"], p["line"]
        rows = files.get(path, "").splitlines()
        valid = type(line) is int and 1 <= line <= len(rows)
        evidence = bool(
            valid
            and rows[line - 1].strip()
            and (p.get("evidence") or "").strip() == rows[line - 1].strip()
        )
        location = dict(filename=path, line=line)
        text = (p.get("title", "") + " " + p.get("explanation", "")).casefold()
        key = (
            path,
            line,
            p.get("category"),
            " ".join(p.get("title", "").casefold().split()),
        )
        candidates = [
            i
            for i, r in enumerate(expected)
            if r["expected_location"] == location
            and r["category"] == p.get("category")
            and any(t.casefold() in text for t in r["terms"])
        ]
        ref = (
            candidates[0]
            if len(candidates) == 1
            and candidates[0] not in used
            and evidence
            and key not in seen
            else None
        )
        if ref is not None:
            used.add(ref)
        matches.append(
            dict(
                ambiguous=candidates if len(candidates) > 1 else [],
                reference_file=any(
                    r["expected_location"]["filename"] == path for r in expected
                ),
                near_line=valid
                and any(
                    r["expected_location"]["filename"] == path
                    and abs(r["expected_location"]["line"] - line) <= 1
                    for r in expected
                ),
                reference=ref,
                duplicate=key in seen,
                correct_file=path in files,
                valid_line=valid,
                accurate_location=any(
                    r["expected_location"] == location for r in expected
                ),
                valid_evidence=evidence,
            )
        )
        seen.add(key)
    return dict(
        matches=matches,
        missed=sorted(set(range(len(expected))) - used),
        categories=[r["category"] for r in expected],
    )


def prf(tp: int, fp: int, fn: int) -> dict:
    return dict(
        tp=tp,
        fp=fp,
        fn=fn,
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, tp + fn),
        f1=ratio(2 * tp, 2 * tp + fp + fn),
    )


def quality(rows: list[dict], category: str | None = None) -> dict:
    tp = fp = fn = 0
    for row in rows:
        for prediction, result in zip(row["predictions"], row["matches"], strict=True):
            if category is None or prediction.get("category") == category:
                if result["reference"] is None:
                    fp += 1
                else:
                    tp += 1
        fn += sum(
            category is None or row["categories"][i] == category for i in row["missed"]
        )
    return prf(tp, fp, fn)


def distribution(values: list[float]) -> dict:
    if not values:
        return dict(n=0, mean=None, median=None, p95=None, total=None)
    return dict(
        n=len(values),
        mean=mean(values),
        median=median(values),
        p95=sorted(values)[ceil(0.95 * len(values)) - 1],
        total=sum(values),
    )


def feedback_rates(counts: dict[str, int]) -> dict:
    return {
        k: ratio(counts.get(k, 0), sum(counts.values()))
        for k in ("helpful", "incorrect", "accepted", "dismissed")
    }


def summarize(rows: list[dict], seed: int = 42) -> dict[str, Any]:
    successes = [r for r in rows if r["status"] == "success"]
    scored = [r for r in successes if "matches" in r]
    failed = [r for r in rows if r["status"] == "failed"]
    binary = [r for r in successes if "binary" in r or "matches" in r]
    cases = Counter(
        (
            r.get("positive", bool(r.get("categories"))),
            r.get("detected", bool(r.get("predictions"))),
        )
        for r in binary
    )
    tp, fp, tn, fn = (
        cases[x] for x in [(True, True), (False, True), (False, False), (True, False)]
    )
    cats = sorted(
        {c for r in scored for c in r["categories"]}
        | {p["category"] for r in scored for p in r["predictions"]}
    )
    per_cat = {c: quality(scored, c) for c in cats}
    micro = quality(scored)
    macro = {}
    for key in ("precision", "recall", "f1"):
        valid = [q[key] for q in per_cat.values() if q[key] is not None]
        macro[key] = mean(valid) if valid else None
    checks = [item for r in scored for item in r["matches"]]
    review = {
        k: ratio(sum(x[k] for x in checks), len(checks))
        for k in (
            "duplicate",
            "correct_file",
            "valid_line",
            "valid_evidence",
            "accurate_location",
        )
    }
    review["unsupported"] = ratio(
        sum(not x["valid_evidence"] for x in checks), len(checks)
    )
    review["relevance"] = micro["precision"]
    events = [e for r in rows for e in r.get("requests", [])]
    calls = [e for e in events if e.get("called")]
    tokens = {
        k: (
            sum(e["usage"][k] for e in calls)
            if calls and all((e.get("usage") or {}).get(k) is not None for e in calls)
            else None
        )
        for k in ("prompt_tokens", "completion_tokens", "total_tokens")
    }
    tokens["reasoning_tokens"] = reasoning_total(calls)
    currencies = {e["price"]["currency"] for e in calls if e.get("price")}
    cost = (
        sum(e["cost"] for e in calls)
        if len(currencies) == 1
        and all(e.get("price") and e.get("cost") is not None for e in calls)
        else None
    )
    prices = {
        k: ratio(cost, n) if cost is not None else None
        for k, n in dict(
            request=len(calls),
            successful_review=len(successes),
            evaluated_case=len(rows),
            correct_finding=micro["tp"],
        ).items()
    }
    partial = [r for r in rows if r["status"] == "partial"]
    errors = Counter(r.get("error", "unknown") for r in failed + partial)
    return dict(
        total=len(rows),
        successful=len(successes),
        failed=len(failed),
        partial=len(partial),
        skipped=len(rows) - len(successes) - len(failed) - len(partial),
        scored=len(binary),
        finding_cases=len(scored),
        coverage=ratio(len(binary), len(rows)),
        analysis=analysis(rows, binary, scored, events, calls, tokens, seed),
        success_rate=ratio(len(successes), len(rows)),
        failure_rate=ratio(len(failed), len(rows)),
        partial_rate=ratio(len(partial), len(rows)),
        timeout_rate=ratio(errors["timeout"], len(rows)),
        invalid_output_rate=ratio(
            sum(
                errors[k]
                for k in (
                    "invalid_json_or_schema",
                    "invalid_fields",
                    "incomplete_response",
                    "empty_choices",
                    "output_token_limit",
                    "empty_response",
                    "invalid_structure",
                    "empty_summary",
                    "unknown_file",
                    "invalid_issue",
                )
            ),
            len(rows),
        ),
        errors=dict(errors),
        cases=dict(
            **prf(tp, fp, fn),
            tn=tn,
            n=len(binary),
            accuracy=ratio(tp + tn, len(binary)),
            specificity=ratio(tn, tn + fp),
            fnr=ratio(fn, fn + tp),
            balanced_accuracy=(
                (tp / (tp + fn) + tn / (tn + fp)) / 2 if tp + fn and tn + fp else None
            ),
            precision_95=wilson(tp, tp + fp),
            accuracy_95=wilson(tp + tn, len(binary)),
            fpr=ratio(fp, tn + fp),
            fpr_95=wilson(fp, tn + fp),
            recall_95=wilson(tp, tp + fn),
        ),
        micro=micro,
        macro=macro,
        category=per_cat,
        language={
            lang: quality([r for r in scored if r["language"] == lang])
            for lang in sorted({r["language"] for r in scored})
        },
        review=review,
        latency_ms={
            k: timing([r[k] for r in rows if r.get(k) is not None])
            for k in (
                "total_ms",
                "inference_ms",
                "retrieval_ms",
                "validation_ms",
                "queue_ms",
                "worker_ms",
                "end_to_end_ms",
            )
        },
        calls=len(calls),
        failed_calls=sum(bool(e.get("error")) for e in calls),
        cache_hits=sum(e.get("cache") == "hit" for e in events),
        tokens=tokens,
        cost=cost,
        currency=next(iter(currencies)) if cost is not None else None,
        cost_per=prices,
    )


def score(row: dict, data: dict, label: dict) -> None:
    """Consume candidate text only in memory. Summary issues carry no line anchors."""
    row["positive"] = label.get("positive", bool(label.get("expected_findings")))
    if "predictions" not in row:
        return
    preds = row["predictions"]
    issues = row.pop("summary_issues", None)

    def identity(p: dict) -> tuple:
        return (p.get("filename"), " ".join(p.get("title", "").casefold().split()))

    titles = {identity(p) for p in preds}
    if issues is not None:
        unique = {identity(p) for p in issues}
        row.update(
            summary_count=len(issues),
            overlap=len(unique & titles),
            summary_only_count=len(unique - titles),
        )
    if row["status"] == "success":
        row.update(binary=True, detected=bool(preds or issues))
        if "expected_findings" in label:
            row.update(match(data, label, preds))
    for p in preds:
        safe = dict(
            line=p["line"],
            filename=p["filename"] if p["filename"] in data["input_diff"] else None,
            category=(
                p["category"] if p["category"] in get_args(Category) else "unknown"
            ),
        )
        for k in ("confidence", "severity"):
            if (
                k == "confidence"
                and type(p.get(k)) in (int, float)
                and 0 <= p[k] <= 1
                or k == "severity"
                and p.get(k) in ("low", "medium", "high")
            ):
                safe[k] = p[k]
        p.clear()
        p.update(safe)
    for e in row.get("requests", []):
        if e.get("model") != e.get("requested_model"):
            e["model"] = "other"
        if e.get("finish_reason") not in (
            None,
            "stop",
            "length",
            "content_filter",
            "tool_calls",
        ):
            e["finish_reason"] = "other"


def timing(values: list) -> dict:
    return dict(
        **distribution(values),
        p50=median(values) if values else None,
        p99=(
            sorted(values)[ceil(0.99 * len(values)) - 1] if len(values) >= 100 else None
        ),
        minimum=min(values, default=None),
        maximum=max(values, default=None),
        sd=pstdev(values) if values else None,
    )


def confusion(row: dict) -> tuple[int, int, int]:
    a = row.get("positive", bool(row.get("categories")))
    b = row.get("detected", bool(row.get("predictions")))
    return int(a and b), int(not a and b), int(a and not b)


def bootstrap(rows: list[dict], seed: int, other: list[dict] | None = None) -> dict:
    """Paired samples share indices. Do not impute undefined replicates."""
    rng = random.Random(seed)
    series: dict[str, list[float]] = {k: [] for k in ("precision", "recall", "f1")}
    if len(rows) >= 2:
        groups = [
            [confusion(r) for r in group]
            for group in ([rows, other] if other is not None else [rows])
        ]
        for _ in range(1000):
            sample = rng.choices(range(len(rows)), k=len(rows))
            results = [
                prf(*(sum(g[i][j] for i in sample) for j in range(3))) for g in groups
            ]
            for k, v in series.items():
                if all(y[k] is not None for y in results):
                    v.append(
                        results[-1][k] - (results[0][k] if other is not None else 0)
                    )
    return {
        k: dict(
            defined=len(v),
            interval=(
                [sorted(v)[int(q * (len(v) - 1))] for q in (0.025, 0.975)]
                if len(v) >= 900
                else None
            ),
        )
        for k, v in series.items()
    }


def calibration(pairs: list[tuple[float, bool]]) -> dict:
    bins = []
    for i in range(10):
        items = [(p, y) for p, y in pairs if min(int(p * 10), 9) == i]
        if items:
            bins.append(
                dict(
                    lower=i / 10,
                    n=len(items),
                    confidence=mean(p for p, y in items),
                    accuracy=mean(int(y) for p, y in items),
                )
            )
    n = len(pairs)
    return dict(
        n=n,
        bins=bins,
        brier=mean((p - int(y)) ** 2 for p, y in pairs) if n >= 30 else None,
        ece=(
            sum(b["n"] * abs(b["accuracy"] - b["confidence"]) for b in bins) / n
            if n >= 30
            else None
        ),
    )


def analysis(
    rows: list,
    binary: list,
    scored: list,
    events: list,
    calls: list,
    tokens: dict,
    seed: int,
) -> dict:
    checks = [m for r in scored for m in r["matches"]]
    n = len(checks)
    hits = sum(m["reference"] is not None for m in checks)
    positives = sum(r.get("positive", bool(r.get("categories"))) for r in rows)
    pairs = [
        (p["confidence"], m["reference"] is not None)
        for r in scored
        for p, m in zip(r["predictions"], r["matches"], strict=True)
        if "confidence" in p and not m.get("ambiguous") and not m["duplicate"]
    ]
    valid = [e["validation"] for e in events if "validation" in e]
    issues = [i for v in valid for i in v.get("rejected_items") or [v]]
    stages = Counter(i.get("stage") for i in issues if i.get("stage"))
    categories = Counter(i.get("category") for i in issues if i.get("category"))
    parsed = sum(bool(v.get("json_parsed")) for v in valid)
    schema = sum(
        bool(v.get("json_parsed"))
        and all(i.get("stage") != "schema" for i in v.get("rejected_items") or [v])
        for v in valid
        if not v.get("schema_unchecked")
    )
    eligible = sum(not v.get("schema_unchecked") for v in valid)
    rejects = Counter(x for r in rows for x in r.get("rejections", []))
    rejected = rejects["evidence_mismatch"] + rejects["outside_changed_lines"]
    accepted = sum(
        len(r.get("predictions", [])) for r in rows if r.get("evidence_checked")
    ) + sum(
        rejects[k]
        for k in ("below_confidence", "below_severity", "duplicate", "comment_limit")
    )

    def total(items: list) -> int | None:
        return (
            sum(e["usage"]["total_tokens"] for e in items)
            if items
            and all(
                (e.get("usage") or {}).get("total_tokens") is not None for e in items
            )
            else None
        )

    success = [r for r in rows if r["status"] == "success"]
    good = total([e for r in success for e in r.get("requests", []) if e.get("called")])
    t = tokens["total_tokens"]
    both = [r for r in binary if "summary_count" in r]
    return dict(
        bootstrap95=bootstrap(binary, seed),
        end_to_end_recall=(
            ratio(sum(confusion(r)[0] for r in binary), positives)
            if not any("checks" in r for r in rows)
            else None
        ),
        planned_positive=positives,
        attempted=sum(r["status"] != "skipped" for r in rows),
        partial_with_findings=sum(
            bool(r.get("predictions")) and r["status"] == "partial" for r in rows
        ),
        unscorable=len(success) - len(binary),
        channels={
            name: dict(
                n=len(both),
                **prf(
                    *(
                        sum(confusion(dict(r, detected=bool(r[key])))[j] for r in both)
                        for j in range(3)
                    )
                ),
            )
            for name, key in (("summary", "summary_count"), ("inline", "predictions"))
        },
        overlap=sum(r["overlap"] for r in both),
        summary_only=sum(r["summary_only_count"] for r in both),
        unique_inline=sum(not m["duplicate"] for m in checks) if scored else None,
        combined_unique_proxy=(
            sum(
                sum(not m["duplicate"] for m in r["matches"])
                + r.get("summary_only_count", 0)
                for r in scored
            )
            if scored
            else None
        ),
        inline_only=sum(len(r["predictions"]) - r["overlap"] for r in both),
        provider_errors=sum(
            str(e.get("error", "")).startswith("provider_") for e in calls
        ),
        timeout_rate=ratio(sum(e.get("error") == "timeout" for e in calls), len(calls)),
        references=hits + sum(len(r["missed"]) for r in scored) if scored else None,
        localization=dict(
            n=n,
            coverage=ratio(sum(m["valid_line"] for m in checks), n),
            file=ratio(sum(m.get("reference_file", False) for m in checks), n),
            exact=ratio(sum(m["accurate_location"] for m in checks), n),
            within_one=ratio(sum(m.get("near_line", False) for m in checks), n),
            incorrect_coordinates=sum(not m["valid_line"] for m in checks),
            duplicate_locations=sum(
                len(r["predictions"])
                - len({(p.get("filename"), p.get("line")) for p in r["predictions"]})
                for r in scored
            ),
        ),
        evidence=dict(
            accepted=accepted,
            rejected=rejected,
            acceptance=ratio(accepted, accepted + rejected),
            rejection=ratio(rejected, accepted + rejected),
            reasons=rejects,
        ),
        structured=dict(
            n=len(valid),
            parsed=parsed,
            json_rate=ratio(parsed, len(valid)),
            schema_n=eligible,
            schema_passed=schema,
            schema_rate=ratio(schema, eligible),
            normalized=sum(bool(v.get("normalization")) for v in valid),
            missing_fields=categories["missing_required_field"],
            required_compliance=ratio(
                sum(
                    not any(
                        i.get("category") == "missing_required_field"
                        for i in v.get("rejected_items") or [v]
                    )
                    for v in valid
                    if v.get("json_parsed") and not v.get("schema_unchecked")
                ),
                sum(
                    bool(v.get("json_parsed")) and not v.get("schema_unchecked")
                    for v in valid
                ),
            ),
            unexpected=categories["unexpected_field"]
            + sum(v.get("ignored_unexpected_fields", 0) for v in valid),
            semantic=stages["semantic"],
            empty_valid=sum(not r.get("detected", r["predictions"]) for r in binary),
            empty_invalid=sum(
                e.get("error") in ("empty_response", "empty_choices") for e in events
            ),
            truncated=sum(bool(v.get("diagnostics_truncated")) for v in valid),
            categories=categories,
        ),
        request_errors=Counter(e["error"] for e in calls if e.get("error")),
        retry_rate=ratio(sum(r.get("attempt", 1) > 1 for r in rows), len(rows)),
        exhausted=sum(e.get("error") == "output_token_limit" for e in events),
        requests_per_review=ratio(len(calls), len(rows)),
        cache_misses=sum(e.get("cache") == "miss" for e in events),
        estimated_tokens={
            k: (
                sum(
                    e["estimated_tokens"][k] for e in calls if e.get("estimated_tokens")
                )
                if any(e.get("estimated_tokens") for e in calls)
                else None
            )
            for k in ("input", "output")
        },
        usage_sources=Counter(e.get("usage_source", "unknown") for e in events),
        estimated_calls=sum("estimated_tokens" in e for e in calls),
        failed_tokens=total([e for e in calls if e.get("error")]),
        tokens_per_review=ratio(t, len(rows)) if t is not None else None,
        tokens_per_success=ratio(good, len(success)) if good is not None else None,
        tokens_per_hit=ratio(t, hits) if t is not None else None,
        request_ms={
            k: timing(
                [
                    e["duration_ms"]
                    for e in calls
                    if e.get("kind") == k and "duration_ms" in e
                ]
            )
            for k in ("summary", "inline")
        },
        overhead_ms=timing(
            [
                r["total_ms"] - r["inference_ms"]
                for r in rows
                if r.get("inference_ms") is not None
            ]
        ),
        proxy_calibration=calibration(pairs),
    )
