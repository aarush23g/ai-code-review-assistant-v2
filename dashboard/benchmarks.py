"""Local benchmark reports, kept separate from repository API data."""

import json
from pathlib import Path

import pandas as pd
import streamlit as st


def render(root: Path) -> None:
    st.title("Review benchmarks")
    st.caption("Synthetic changes · frozen inputs · provisional reference labels")
    paths = {
        p.parent.name: p
        for d in ("reports", "artifacts")
        for p in sorted((root / d).glob("*/report.json"))
    }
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
    if plan["mode"] == "offline":
        st.info("Integrity checks only. No predictions.")
        st.json(groups)
        return
    if plan["configurations"][0]["provider"] == "mock":
        st.warning("Mock provider. These measurements test pipeline behavior only.")
    elif plan["mode"] == "baseline":
        st.info(
            "Ruff baseline · Python only · F401, F601 and F841. Other languages are skipped."
        )
    st.sidebar.caption("No live measurements in the bundled reports.")
    st.sidebar.write("Dataset", plan["version"], "Split", plan["split"])
    st.sidebar.write("Prompt", plan["prompt_version"])
    current = st.sidebar.selectbox("Configuration", list(groups))
    metrics = groups[current]
    cols = st.columns(4)
    for col, k in zip(cols, ["total", "scored", "skipped", "failed"], strict=True):
        col.metric(k.title(), metrics[k])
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
            "A case hit means at least one finding. Finding scores require a location, category and text match."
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
            st.dataframe(pd.json_normalize(report["comparisons"]))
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
