from collections import Counter
from math import ceil, sqrt
from statistics import mean, median
from typing import Any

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
        ref = next(
            (
                i
                for i, r in enumerate(expected)
                if i not in used
                and r["expected_location"] == location
                and r["category"] == p.get("category")
                and any(t.casefold() in text for t in r["terms"])
            ),
            None,
        )
        if ref is not None:
            used.add(ref)
        matches.append(
            dict(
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


def summarize(rows: list[dict]) -> dict[str, Any]:
    successes = [r for r in rows if r["status"] == "success"]
    scored = [r for r in successes if "matches" in r]
    failed = [r for r in rows if r["status"] == "failed"]
    cases = Counter((bool(r["categories"]), bool(r["predictions"])) for r in scored)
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
            if calls and all(e.get("usage") for e in calls)
            else None
        )
        for k in ("prompt_tokens", "completion_tokens", "total_tokens")
    }
    tokens["reasoning_tokens"] = reasoning_total(calls)
    currencies = {e["price"]["currency"] for e in calls if e.get("price")}
    cost = (
        sum(e["cost"] for e in calls)
        if len(currencies) == 1 and all(e.get("cost") is not None for e in calls)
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
    errors = Counter(r.get("error", "unknown") for r in failed)
    return dict(
        total=len(rows),
        successful=len(successes),
        failed=len(failed),
        skipped=len(rows) - len(successes) - len(failed),
        scored=len(scored),
        coverage=ratio(len(scored), len(rows)),
        success_rate=ratio(len(successes), len(rows)),
        failure_rate=ratio(len(failed), len(rows)),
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
            k: distribution([r[k] for r in rows if r.get(k) is not None])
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
