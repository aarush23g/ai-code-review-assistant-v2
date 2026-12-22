"""Local benchmark reports, kept separate from repository API data."""

import json
import re
from pathlib import Path

import pandas as pd
import streamlit as st


def allowed(root: Path, path: Path) -> bool:
    return bool(
        path.is_relative_to(root)
        and re.fullmatch(r"[\w-]{1,60}", path.parent.name)
        and path.is_file()
        and path.resolve() == root.resolve() / path.relative_to(root)
    )


def render(root: Path) -> None:
    try:
        page(root)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError):
        st.warning(
            "Incomplete or invalid report. Inspect local checkpoints before resuming."
        )


def score_table(groups: dict) -> None:
    rows = []
    for name, c in groups.items():
        row = {"Configuration": name}
        for k in (
            "precision",
            "recall",
            "f1",
            "accuracy",
            "balanced_accuracy",
            "fpr",
            "fnr",
        ):
            value = c.get(k)
            row[k.upper()] = f"{value:.2%}" if value is not None else "Unavailable"
        rows.append(row)
    st.dataframe(rows, use_container_width=True, hide_index=True)


def derived_view(folder: Path) -> None:
    from evaluation.benchmark.recovery import inspect_runs, read

    result = read(folder / "derived.json")
    names = [s["run_id"] for s in result["sources"]]
    if (
        not names
        or inspect_runs(folder.parent, names) != result
        or len(result["paired_cases"]) != 2
    ):
        raise ValueError("Unverified comparison")
    plan = read(folder.parent / names[0] / "plan.json")
    st.text(
        " / ".join(
            str(plan.get(k, "Unavailable"))
            for k in ("dataset", "version", "mode", "prompt_version")
        )
    )
    st.caption(
        "Historical paired comparison · only cases with two successful predictions qualify."
    )
    count = len(result["comparable"])
    st.table(
        [
            {
                "Planned predictions": result["planned"],
                "Saved": result["saved"],
                "Paired cases": count,
                "Excluded cases": len(result["states"]) - count,
                "Recorded calls": result["recorded_calls"],
                "Recorded tokens": result["recorded_tokens"],
            }
        ]
    )
    score_table(result["paired_cases"])
    st.table(
        [
            {"Configuration": k, **{key: c[key] for key in ("tp", "fp", "fn", "tn")}}
            for k, c in result["paired_cases"].items()
        ]
    )
    excluded = [
        {"Case": case, **states}
        for case, states in result["states"].items()
        if case not in result["comparable"]
    ]
    if excluded:
        st.table(excluded)
    if result["counts"].get("uncertain"):
        st.info("Interrupted attempt. Overall tokens and expenditure are unknown.")
    st.json(result["sources"])


def page(root: Path) -> None:
    st.title("Review benchmarks")
    st.caption("Frozen inputs and provisional reference labels")
    for derived in sorted((root / "artifacts").glob("*/derived.json")):
        if allowed(root, derived):
            with st.expander("Derived offline inspection / " + derived.parent.name):
                try:
                    derived_view(derived.parent)
                except (
                    ValueError,
                    KeyError,
                    TypeError,
                    IndexError,
                    AttributeError,
                    OSError,
                ):
                    st.info(
                        "Cannot verify this comparison against its original plans and checkpoints."
                    )
    paths = {
        p.parent.name: p
        for d in ("reports", "artifacts")
        for p in sorted((root / d).glob("*/report.json"))
        if allowed(root, p)
    }
    incomplete = [
        p.parent.name
        for p in sorted((root / "artifacts").glob("*/plan.json"))
        if allowed(root, p) and not p.with_name("report.json").exists()
    ]
    if incomplete:
        st.sidebar.info(
            "Incomplete runs without aggregate scores: " + ", ".join(incomplete)
        )
    if not paths:
        st.info(
            "No reports yet. Run python -m evaluation.benchmark --mode baseline --split all --run-id local"
        )
        return
    names = sorted(paths, key=lambda k: (k != "v1-baseline", k))
    selected = st.sidebar.selectbox("Run", names)
    report = json.loads(paths[selected].read_text(encoding="utf8"))
    plan = report["plan"]
    groups = report["metrics"]
    st.caption(
        f"Mode {plan['mode']} | Dataset {plan.get('dataset','quality')} | {plan.get('case_count','unknown')} planned cases"
    )
    if not groups:
        st.info("No metrics available yet.")
        return
    if plan["mode"] == "offline":
        st.info("Integrity checks only. No predictions.")
        with st.expander("Integrity diagnostics"):
            st.json(groups)
        return
    if plan["configurations"][0]["provider"] == "mock":
        st.warning("Mock provider. These measurements test pipeline behavior only.")
    elif plan["mode"] == "baseline":
        st.info(
            "Ruff baseline · Python only · F401, F601 and F841. Other languages are skipped."
        )
    elif plan["mode"] == "live":
        st.info("Historical live inference. Scores apply only to this report.")
    if paths[selected].parent.parent.name == "reports":
        st.sidebar.caption("Bundled evidence. No live measurements.")
    st.sidebar.write("Dataset", plan["version"], "Split", plan["split"])
    st.sidebar.write("Prompt", plan["prompt_version"])
    current = st.sidebar.selectbox("Configuration", list(groups))
    metrics = groups[current]
    if metrics.get("partial"):
        st.warning(f"{metrics['partial']} partial reviews excluded from scoring.")
    cols = st.columns(4)
    for col, k in zip(cols, ["total", "scored", "skipped", "failed"], strict=True):
        col.metric(k.title(), metrics[k])
    st.caption(
        "Case detection by configuration · rates are unavailable when denominators are undefined."
    )
    score_table({name: group["cases"] for name, group in groups.items()})
    st.table(
        [
            {
                "Configuration": name,
                "Saved": sum(
                    r.get("configuration") == name for r in report.get("rows", [])
                ),
                "Scored": group["scored"],
                "Coverage": (
                    f"{group['scored']/plan['case_count']:.1%}"
                    if plan.get("case_count")
                    else "Unavailable"
                ),
                "Pricing": str(group.get("pricing_basis") or "Unavailable"),
            }
            for name, group in groups.items()
        ]
    )
    st.table(
        [
            {k: c.get(k) for k in ("id", "provider", "model", "enable_thinking")}
            for c in plan["configurations"]
        ]
    )
    intervals = [
        {"Metric": k, "Lower": v[0], "Upper": v[1]}
        for k, v in metrics["cases"].items()
        if k.endswith("_95") and isinstance(v, list) and len(v) == 2
    ]
    if intervals:
        with st.expander("95% case intervals"):
            st.table(intervals)
    if "analysis" in metrics:
        extra(root, paths[selected], report, current)
    quality, detail, speed, failures = st.tabs(
        ["Quality", "Breakdown", "Timing and usage", "Failures"]
    )
    with quality:
        st.subheader("Finding scores and case false positive rate")
        data = pd.DataFrame(
            [
                dict(
                    configuration=k,
                    precision=v["micro"]["precision"],
                    recall=v["micro"]["recall"],
                    F1=v["micro"]["f1"],
                    FPR=v["cases"]["fpr"],
                )
                for k, v in groups.items()
            ]
        ).set_index("configuration")
        if data.count().sum():
            st.bar_chart(data.T, stack=False, height=235)
            st.dataframe(data, use_container_width=True)
        else:
            st.info("No defined scores.")
        st.subheader("Case confusion matrix")
        c = metrics["cases"]
        st.table(
            pd.DataFrame(
                {"Finding": [c["tp"], c["fp"]], "No finding": [c["fn"], c["tn"]]},
                index=["Issue", "Clean"],
            )
        )
        st.caption(
            "A case hit means at least one finding. Finding scores require a location, category and text match. Historical binary records have no finding scores."
        )
    with detail:
        for k in ("category", "language"):
            values = metrics[k]
            if values:
                st.subheader(k.title())
                table = pd.DataFrame.from_dict(values, orient="index")
                st.bar_chart(table[["precision", "recall", "f1"]], stack=False)
                st.dataframe(table)
        if report["comparisons"]:
            st.subheader("Paired differences")
            if plan["mode"] == "ablation":
                st.caption(
                    "C minus B adds context. D minus C validates findings. E minus D consolidates duplicates."
                )
            with st.expander("Paired diagnostics"):
                st.json(report["comparisons"])
        with st.expander("Review diagnostics"):
            st.json(metrics["review"])
    with speed:
        st.subheader("Latency in milliseconds")
        times = [
            r["total_ms"]
            for r in report["rows"]
            if r["configuration"] == current and "total_ms" in r
        ]
        if times:
            st.bar_chart(pd.Series(times, name="Review duration"))
            st.dataframe(pd.DataFrame.from_dict(metrics["latency_ms"], orient="index"))
            st.bar_chart(
                pd.DataFrame(
                    {
                        "P95": {
                            k: v["latency_ms"]["total_ms"]["p95"]
                            for k, v in groups.items()
                        }
                    }
                )
            )
        else:
            st.info("No timed reviews.")
        for field in ("tokens", "cost"):
            values = {
                k: (v["tokens"]["total_tokens"] if field == "tokens" else v["cost"])
                for k, v in groups.items()
            }
            if any(x is not None for x in values.values()):
                st.bar_chart(pd.DataFrame({field: values}))
            else:
                st.info("No reported " + field + " available.")
    with failures:
        if metrics["errors"]:
            st.bar_chart(pd.DataFrame({"Failed cases": metrics["errors"]}))
        else:
            st.info("No failed cases in this configuration.")
        st.dataframe(
            [
                dict(
                    case=r["case_id"],
                    status=r["status"],
                    reason=r.get("error"),
                    missed=len(r.get("missed", [])),
                    rejected=len(r.get("rejections", [])),
                )
                for r in report["rows"]
                if r["configuration"] == current
            ]
        )


def extra(root: Path, path: Path, report: dict, current: str) -> None:
    m = report["metrics"][current]
    a = m["analysis"]
    rows = [r for r in report["rows"] if r["configuration"] == current]
    st.subheader("Complete case detection")
    for col, key in zip(
        st.columns(4), ("completion", "precision", "recall", "f1"), strict=True
    ):
        value = m["success_rate"] if key == "completion" else m["cases"][key]
        col.metric(key.title(), "Unavailable" if value is None else f"{value:.1%}")
    st.caption(
        "A case hit uses either channel. Inline scores below require anchored reference evidence."
    )
    with st.expander("Configuration, reliability and intervals"):
        st.json(
            [
                {k: c.get(k) for k in ("id", "provider", "model", "enable_thinking")}
                for c in report["plan"]["configurations"]
            ]
        )
        st.json(report["execution"])
        st.json(m["cases"])
        st.json(a["bootstrap95"])
        st.json(a["structured"])
        st.json(
            dict(
                channels=a["channels"],
                requests_per_review=a["requests_per_review"],
                request_ms=a["request_ms"],
                tokens=m["tokens"],
                cost=m["cost"],
                basis=m["pricing_basis"],
            )
        )
    with st.expander("Localization and evidence"):
        st.json(a["localization"])
        st.json(a["evidence"])
    with st.expander("Confidence and reference agreement"):
        c = a["proxy_calibration"]
        st.caption(
            f"{c['n']} unique scored inline predictions. Provisional proxy only. Below 30 observations aggregate calibration is unavailable."
        )
        if c["bins"]:
            st.dataframe(c["bins"])
        st.json(dict(brier=c["brier"], ece=c["ece"]))
    with st.expander("Failure analysis and case inspection"):
        st.json(report["failures"][current])
        if rows:
            case = st.selectbox("Case", [r["case_id"] for r in rows])
            row = next(r for r in rows if r["case_id"] == case)
            st.json(
                {
                    k: row.get(k)
                    for k in (
                        "positive",
                        "detected",
                        "status",
                        "error",
                        "summary_count",
                        "overlap",
                        "matches",
                        "missed",
                        "rejections",
                    )
                }
            )
            st.json([e.get("validation", {}) for e in row.get("requests", [])])
    st.caption("Local sanitized exports")
    for col, file in zip(
        st.columns(3), ("report.json", "cases.csv", "report.md"), strict=True
    ):
        artifact = path.with_name(file)
        if allowed(root, artifact):
            col.download_button(file, artifact.read_bytes(), file_name=file)
