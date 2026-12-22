import csv
import json
from collections import defaultdict
from pathlib import Path

from evaluation.benchmark.scoring import bootstrap, ratio, summarize


def save(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf8")
    tmp.replace(path)


def contrasts(groups: dict, rows: list[dict], seed: int = 42) -> list[dict]:
    keys = list(groups)
    if len(keys) < 2:
        return []
    output = []
    for a, b in zip(keys, keys[1:], strict=False):
        paired = {
            r["case_id"]
            for r in rows
            if r["configuration"] == a and ("matches" in r or "binary" in r)
        } & {
            r["case_id"]
            for r in rows
            if r["configuration"] == b and ("matches" in r or "binary" in r)
        }
        left, right = (
            summarize(
                [r for r in rows if r["configuration"] == k and r["case_id"] in paired]
            )
            for k in (a, b)
        )

        def values(m: dict) -> dict:
            return dict(
                f1=m["micro"]["f1"],
                precision=m["micro"]["precision"],
                recall=m["micro"]["recall"],
                fpr=m["cases"]["fpr"],
                case_precision=m["cases"]["precision"],
                case_recall=m["cases"]["recall"],
                case_f1=m["cases"]["f1"],
                false_positives=m["cases"]["fp"],
                mean_ms=m["latency_ms"]["total_ms"]["mean"],
                tokens=m["tokens"]["total_tokens"],
                cost=m["cost"],
            )

        x, y = values(left), values(right)
        x["failure_rate"] = groups[a]["failure_rate"]
        y["failure_rate"] = groups[b]["failure_rate"]
        previous, current = (
            {r["case_id"]: r for r in rows if r["configuration"] == k} for k in (a, b)
        )
        changes: dict[str, list[str]] = {
            k: [] for k in ("improved", "regressed", "unchanged", "incomparable")
        }
        for case in sorted(previous.keys() | current.keys()):
            if case not in paired:
                changes["incomparable"].append(case)
                continue
            old, new = (
                r["positive"] == r["detected"] for r in (previous[case], current[case])
            )
            changes[
                "unchanged" if old == new else "improved" if new else "regressed"
            ].append(case)
        output.append(
            dict(
                previous=a,
                current=b,
                paired=len(paired),
                before=x,
                after=y,
                case_changes=changes,
                bootstrap95=bootstrap(
                    [previous[k] for k in sorted(paired)],
                    seed,
                    [current[k] for k in sorted(paired)],
                ),
                relative={
                    k: (y[k] - x[k]) / x[k] if x[k] and y[k] is not None else None
                    for k in x
                },
                delta={
                    k: y[k] - x[k] if x[k] is not None and y[k] is not None else None
                    for k in x
                },
            )
        )
    return output


def failures(rows: list[dict]) -> dict:
    counts: dict[str, list] = defaultdict(list)
    for r in rows:
        observed = set(r.get("rejections", []))
        inferred = set()
        if r.get("error"):
            observed.add(r["error"])
        for e in r.get("requests", []):
            v = e.get("validation", {})
            for i in v.get("rejected_items") or [v]:
                if v.get("response_chars") == 0:
                    observed.add("empty_response")
                if i.get("category"):
                    observed.add(i["category"])
                if i.get("stage"):
                    observed.add(i["stage"] + "_failure")
                if i.get("field_path", "").endswith(".confidence"):
                    observed.add("invalid_confidence")
                if i.get("field_path", "").endswith(".severity"):
                    observed.add("invalid_severity")
            if e.get("consistency_warnings"):
                inferred.add("consistency_warning")
        if "binary" in r:
            if r["positive"] != r["detected"]:
                inferred.add("false_negative" if r["positive"] else "false_positive")
            if r.get("missed"):
                inferred.add("missed_reference")
            if "summary_count" in r and bool(r["summary_count"]) != bool(
                r["predictions"]
            ):
                inferred.add("channel_disagreement")
            for m in r.get("matches", []):
                if m["duplicate"]:
                    observed.add("duplicate")
                if m["ambiguous"]:
                    inferred.add("manual_review")
                if not m["correct_file"]:
                    observed.add("unknown_file")
                if not m["valid_line"]:
                    observed.add("invalid_line")
                if not m["valid_evidence"]:
                    observed.add("unsupported_evidence")
                if m["reference"] is None:
                    inferred.add("unmatched_finding")
        for k in observed | inferred:
            counts[("observed." if k in observed else "inferred.") + k].append(
                r["case_id"]
            )
    return {
        k: dict(
            cases=v,
            count=len(v),
            fraction=ratio(len(v), len(rows)),
            action=(
                "Adjudicate against the frozen reference"
                if k.startswith("inferred")
                else "Inspect request and validation diagnostics"
            ),
        )
        for k, v in sorted(counts.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    }


def cell(value: object) -> object:
    if isinstance(value, dict | list):
        return json.dumps(value)
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n"))
        or value.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + value
    return value


def export(
    folder: Path,
    plan: dict,
    rows: list[dict],
    wall: float | None = None,
    resumed: bool = False,
) -> dict:
    groups = {
        cfg["id"]: summarize(
            [r for r in rows if r["configuration"] == cfg["id"]], plan["seed"]
        )
        for cfg in plan["configurations"]
    }
    for cfg in plan["configurations"]:
        groups[cfg["id"]]["pricing_basis"] = cfg["pricing_basis"]
    report: dict = dict(
        plan=plan,
        rows=rows,
        metrics=groups,
        comparisons=contrasts(groups, rows, plan["seed"]),
        failures={
            k: failures([r for r in rows if r["configuration"] == k]) for k in groups
        },
        execution=dict(
            state="finished",
            session_seconds=wall,
            resumed=resumed,
            reviews_per_second=(
                len(rows) / wall
                if wall and not resumed and plan["mode"] != "offline"
                else None
            ),
        ),
        limitations=[
            (
                "Historical binary group labels only"
                if plan["dataset"] == "historical"
                else "Synthetic provisional labels"
            ),
            "Exact anchors and term matching are proxies. No independent semantic adjudication.",
            "Case bootstrap 95% percentile intervals, 1000 seeded draws, minimum 900 defined. Small nonrandom sample.",
            "Mock runs are contract tests only",
            "No inference cost without usage and prices",
        ],
    )
    if any(m["pricing_basis"] == "nvidia_build_free" for m in groups.values()):
        report["limitations"].append(
            "NVIDIA Build free-tier expenditure uses account-holder confirmed rates. "
            "Commercial pricing and remaining quota are unknown."
        )

    fields = [
        "case_id",
        "mode",
        "provider",
        "configuration",
        "pricing_basis",
        "language",
        "status",
        "error",
        "attempt",
        "job_id",
        "review_id",
        "total_ms",
        "retrieval_ms",
        "validation_ms",
        "inference_ms",
        "queue_ms",
        "worker_ms",
        "end_to_end_ms",
        "positive",
        "detected",
        "summary_count",
        "overlap",
        "predictions",
        "matches",
        "missed",
        "requests",
        "rejections",
        "rejection_details",
    ]
    with (folder / "cases.csv.part").open("w", newline="", encoding="utf8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            row = dict(
                row,
                mode=plan["mode"],
                provider=next(
                    cfg["provider"]
                    for cfg in plan["configurations"]
                    if cfg["id"] == row["configuration"]
                ),
                pricing_basis=groups[row["configuration"]]["pricing_basis"],
            )
            writer.writerow({k: cell(row[k]) for k in fields if k in row})
    (folder / "cases.csv.part").replace(folder / "cases.csv")
    lines = [
        f"# {plan['run_id']} | {plan['mode']}",
        "",
        *report["limitations"],
        (
            "MOCK ONLY"
            if plan["configurations"][0]["provider"] == "mock"
            else plan["mode"]
        ),
        plan["timestamp"],
        plan["fingerprint"],
        plan["revision"],
        plan["checksum"],
        plan["version"],
        plan["prompt_version"],
        "Reproduce as a plan with " + plan["reproduce"],
        "Inline proxy scores and combined case FPR",
        "",
        *[
            f"{key} uses {m['pricing_basis']} pricing. Recorded cost "
            + (
                f"{m['cost']} {m['currency']}"
                if m["cost"] is not None
                else "unavailable"
            )
            for key, m in groups.items()
        ],
        "",
        "| Config | Cases | Succeeded | Partial | Failed | Skipped | Precision | Recall | F1 | Case FPR | P95 ms |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for key, m in groups.items():
        values = [
            key,
            m["total"],
            m["successful"],
            m["partial"],
            m["failed"],
            m["skipped"],
            m["micro"]["precision"],
            m["micro"]["recall"],
            m["micro"]["f1"],
            m["cases"]["fpr"],
            m["latency_ms"]["total_ms"]["p95"],
        ]
        lines.append(
            "| "
            + " | ".join("unavailable" if v is None else str(v) for v in values)
            + " |"
        )
    for k, m in groups.items():
        lines.extend(
            [
                f"## {k}",
                "~~~json",
                json.dumps(
                    dict(
                        config=next(c for c in plan["configurations"] if c["id"] == k),
                        cases=m["cases"],
                        tokens=m["tokens"],
                        failures=report["failures"][k],
                        intervals=m["analysis"]["bootstrap95"],
                    ),
                    indent=2,
                ),
                "~~~",
            ]
        )
    if report["comparisons"]:
        lines.extend(
            [
                "## Paired comparison",
                "~~~json",
                json.dumps(report["comparisons"], indent=2),
                "~~~",
            ]
        )
    (folder / "report.md.part").write_text(
        "\n".join(lines)
        + "\n\nSee report.json for full configuration, subgroups, usage and comparisons. See cases.csv for individual outcomes.\n",
        encoding="utf8",
    )
    (folder / "report.md.part").replace(folder / "report.md")
    save(folder / "report.json", report)
    return report
