import csv
import json
from pathlib import Path

from evaluation.benchmark.scoring import summarize


def save(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf8")
    tmp.replace(path)


def contrasts(groups: dict, rows: list[dict]) -> list[dict]:
    keys = list(groups)
    if len(keys) < 2:
        return []
    output = []
    for a, b in zip(keys, keys[1:], strict=False):
        paired = {
            r["case_id"] for r in rows if r["configuration"] == a and "matches" in r
        } & {r["case_id"] for r in rows if r["configuration"] == b and "matches" in r}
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
                mean_ms=m["latency_ms"]["total_ms"]["mean"],
                tokens=m["tokens"]["total_tokens"],
                cost=m["cost"],
            )

        x, y = values(left), values(right)
        output.append(
            dict(
                previous=a,
                current=b,
                paired=len(paired),
                delta={
                    k: y[k] - x[k] if x[k] is not None and y[k] is not None else None
                    for k in x
                },
            )
        )
    return output


def export(folder: Path, plan: dict, rows: list[dict]) -> dict:
    groups = {
        cfg["id"]: summarize([r for r in rows if r["configuration"] == cfg["id"]])
        for cfg in plan["configurations"]
    }
    report = dict(
        plan=plan,
        rows=rows,
        metrics=groups,
        comparisons=contrasts(groups, rows),
        limitations=[
            "Synthetic provisional labels",
            "Exact anchors and term matching are proxies",
            "Mock runs are contract tests only",
            "No inference cost without usage and prices",
        ],
    )
    save(folder / "report.json", report)
    fields = [
        "case_id",
        "configuration",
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
        "predictions",
        "matches",
        "missed",
        "requests",
        "rejections",
    ]
    with (folder / "cases.csv").open("w", newline="", encoding="utf8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    k: json.dumps(row[k]) if isinstance(row[k], list | dict) else row[k]
                    for k in fields
                    if k in row
                }
            )
    lines = [
        f"# {plan['run_id']} | {plan['mode']}",
        "",
        *report["limitations"],
        "",
        "| Config | Cases | Succeeded | Failed | Skipped | Precision | Recall | F1 | Case FPR | P95 ms |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for key, m in groups.items():
        values = [
            key,
            m["total"],
            m["successful"],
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
    (folder / "report.md").write_text(
        "\n".join(lines)
        + "\n\nSee report.json for full configuration, subgroups, usage and comparisons. See cases.csv for individual outcomes.\n",
        encoding="utf8",
    )
    return report
