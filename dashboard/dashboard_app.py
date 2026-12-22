"""
AI Code Review Assistant — Metrics Dashboard

A Streamlit dashboard for monitoring review operations, token usage,
review quality, and model performance.

Usage:
    streamlit run dashboard/dashboard_app.py
"""

import sys
from pathlib import Path

# Fix name collision: Streamlit adds dashboard/ to sys.path, causing import app to conflict with dashboard/dashboard_app.py
dashboard_path = Path(__file__).parent.resolve()
sys.path = [p for p in sys.path if Path(p).resolve() != dashboard_path]

# Ensure repository root is in sys.path
root_path = Path(__file__).parent.parent.resolve()
if str(root_path) not in [str(Path(p).resolve()) for p in sys.path]:
    sys.path.insert(0, str(root_path))

import json  # noqa: E402
import sqlite3  # noqa: E402

import streamlit as st  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from evaluation.metrics import load_metrics_file  # noqa: E402

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="AI Code Review Dashboard",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.sidebar.title("CodeSaver AI")
settings = get_settings()
if (
    settings.production
    or settings.dashboard_api_url
    or settings.database_url
    or settings.access_grants
):
    from dashboard.operations import operations

    operations(settings.dashboard_api_url or "http://127.0.0.1:8000")
    st.stop()
if (
    st.sidebar.radio(
        "Workspace",
        ["Reviews", "Benchmarks"],
        index=int(st.query_params.get("view") == "benchmark"),
    )
    == "Benchmarks"
):
    from dashboard.benchmarks import render

    render(root_path / "evaluation")
    st.stop()
DB_PATH = Path(__file__).parent.parent / settings.review_metrics_db_path
EVAL_RESULTS_DIR = Path(__file__).parent.parent / "evaluation" / "results"


def load_review_data() -> list[dict]:
    if not DB_PATH.is_file():
        return []
    from contextlib import closing

    from app.api.routes.operations import project_telemetry

    with closing(
        sqlite3.connect(DB_PATH.resolve().as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.row_factory = sqlite3.Row
        tables = {
            r[0]
            for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "review_runs" not in tables:
            return []
        join = " LEFT JOIN ai_runs a ON r.id=a.run_id" if "ai_runs" in tables else ""
        fields = ",a.telemetry" if join else ""
        runs = [
            dict(r)
            for r in db.execute(
                "SELECT r.*"
                + fields
                + " FROM review_runs r"
                + join
                + " ORDER BY r.id DESC"
            )
        ]
        for run in runs:
            if run.get("telemetry"):
                project_telemetry(run)
            else:
                run.pop("telemetry", None)
        return runs


@st.cache_data(ttl=60)
def load_eval_metrics() -> list[dict]:
    """Load evaluation metrics files."""
    if not EVAL_RESULTS_DIR.exists():
        return []
    metrics_files = sorted(EVAL_RESULTS_DIR.glob("*_metrics.json"))
    results = []
    for f in metrics_files:
        source = f.with_name(f.name.removesuffix("_metrics.json") + ".json")
        if (
            source.is_file()
            and json.loads(source.read_text(encoding="utf8")).get("base_url")
            == "simulated"
        ):
            continue
        data = load_metrics_file(f)
        data["_file"] = f.name
        results.append(data)
    return results


# ---------------------------------------------------------------------------
def local_reviews(rows: list[dict]) -> None:
    from collections import Counter
    from statistics import mean

    from dashboard.operations import breakdown, cards, render, total

    st.title("Review history")
    st.caption("Local SQLite · read only")
    repo = st.sidebar.selectbox(
        "Repository",
        ["", *sorted({r["repository"] for r in rows})],
        format_func=lambda x: x or "All local repositories",
    )
    rows = [r for r in rows if not repo or r["repository"] == repo]
    outcomes = []
    for status in sorted({r["status"] for r in rows}):
        group = [r for r in rows if r["status"] == status]
        outcomes.append(
            dict(
                status=status,
                total=len(group),
                issues=total(group, "summary_issue_count"),
                findings=total(group, "inline_finding_count"),
                usage_known=sum(r.get("total_tokens") is not None for r in group),
            )
        )
    latencies = [r["duration_ms"] for r in rows if r.get("duration_ms") is not None]
    tokens = [r["total_tokens"] for r in rows if r.get("total_tokens") is not None]
    render(
        dict(
            reviews=rows,
            outcomes=outcomes,
            summary=dict(
                reviews=len(rows),
                tokens=sum(tokens) if tokens else None,
                latency_ms=mean(latencies) if latencies else None,
            ),
        ),
        local=True,
    )
    if not rows:
        return
    with st.expander("Review quality and activity"):
        cards(
            Issues=total(rows, "summary_issue_count"),
            Findings=total(rows, "inline_finding_count"),
            Comments=total(rows, "inline_comment_count"),
        )
        breakdown(Counter(r["mode"] for r in rows if r.get("mode")), "Review modes")
        if latencies:
            st.caption("Processing duration in milliseconds")
            st.bar_chart({"Latency": latencies})
        totals = []
        for name in sorted({r["repository"] for r in rows}):
            subset = [r for r in rows if r["repository"] == name]
            totals.append(
                dict(
                    repository=name,
                    issues=total(subset, "summary_issue_count"),
                    tokens=total(subset, "total_tokens"),
                )
            )
        st.dataframe(totals, use_container_width=True, hide_index=True)
        by_day: Counter = Counter()
        for r in rows:
            if r.get("total_tokens") is not None and r.get("created_at"):
                by_day[r["created_at"][:10]] += r["total_tokens"]
        if by_day:
            import pandas as pd

            st.line_chart(
                pd.Series(
                    dict(sorted(by_day.items())), name="Cumulative reported tokens"
                ).cumsum()
            )
    with st.expander("What-if pricing calculator"):
        st.caption(
            "Hypothetical USD per thousand tokens. Independent of configured rates and billing."
        )
        a = st.number_input("Input rate", min_value=0.0, value=0.0004, format="%.4f")
        b = st.number_input(
            "Completion rate", min_value=0.0, value=0.0016, format="%.4f"
        )
        x, y = total(rows, "prompt_tokens"), total(rows, "completion_tokens")
        if x is None or y is None:
            st.info("Unavailable until every selected review has both token counts.")
        else:
            cost = (x * a + y * b) / 1000
            cards(
                Input=x,
                Completion=y,
                Estimated_USD=f"{cost:.6f}",
                Mean_USD=f"{cost/len(rows):.6f}",
            )
            st.bar_chart({"Input": [x], "Completion": [y]})
            cards(Mean_input=x / len(rows), Mean_completion=y / len(rows))


try:
    local_reviews(load_review_data())
except (sqlite3.Error, ValueError, KeyError, AttributeError, TypeError):
    st.warning("Local history is unavailable. Check the SQLite path and schema.")
with st.expander("Historical model performance"):
    try:
        eval_metrics = load_eval_metrics()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        st.warning("Historical metrics could not be read.")
        eval_metrics = []
    valid = [m for m in eval_metrics if m.get("scored_cases", 1) > 0]
    if not valid:
        st.info(
            "No successful genuine legacy evaluations. Failed and simulated runs are excluded. Choose Benchmarks in the sidebar for frozen quality runs."
        )
    else:
        st.subheader("Model Comparison")

        # Side-by-side comparison
        comparison_data = []
        for m in valid:
            comparison_data.append(
                {
                    "Model": m.get("model", "unknown"),
                    "Mode": m.get("mode", "—"),
                    "Recall": f"{m.get('detection_rate_recall', 0):.1%}",
                    "Precision": f"{m.get('precision', 0):.1%}",
                    "F1 Score": f"{m.get('f1_score', 0):.1%}",
                    "FP Rate": f"{m.get('false_positive_rate', 0):.1%}",
                    "Line Accuracy": f"{m.get('avg_line_accuracy', 0):.1%}",
                    "Avg Latency": f"{m.get('latency', {}).get('avg_total_ms', 0):,.0f}ms",
                    "Cost/Review": (
                        "Unavailable"
                        if m.get("cost_estimate", {}).get("cost_per_review_usd") is None
                        else "$"
                        + format(m["cost_estimate"]["cost_per_review_usd"], ".6f")
                    ),
                }
            )
        st.dataframe(comparison_data, use_container_width=True)

        st.markdown("---")

        # Per-model details
        for m in valid:
            model_name = m.get("model", "unknown")
            with st.container():
                st.text(str(model_name))
                col1, col2 = st.columns(2)

                with col1:
                    st.subheader("Detection by Category")
                    cats = m.get("category_breakdown", {})
                    if cats:
                        cat_data = []
                        for cat, stats in sorted(
                            cats.items(),
                            key=lambda x: x[1].get("recall", 0),
                            reverse=True,
                        ):
                            cat_data.append(
                                {
                                    "Category": cat,
                                    "Total": stats.get("total", 0),
                                    "Detected": stats.get("detected", 0),
                                    "Recall": f"{stats.get('recall', 0):.0%}",
                                }
                            )
                        st.dataframe(cat_data, use_container_width=True)

                with col2:
                    st.subheader("Confidence Calibration")
                    cal = m.get("confidence_calibration", {})
                    if cal:
                        cal_data = []
                        for label, data in cal.items():
                            cal_data.append(
                                {
                                    "Bin": label,
                                    "Range": data.get("range", ""),
                                    "Total": data.get("total", 0),
                                    "Correct": data.get("correct", 0),
                                    "Accuracy": f"{data.get('accuracy', 0):.0%}",
                                }
                            )
                        st.dataframe(cal_data, use_container_width=True)

                # Classification matrix
                clf = m.get("classification", {})
                if clf:
                    st.subheader("Classification Matrix")
                    matrix_data = [
                        {
                            "": "Predicted Positive",
                            "Actually Vulnerable": clf.get("true_positives", 0),
                            "Actually Safe": clf.get("false_positives", 0),
                        },
                        {
                            "": "Predicted Negative",
                            "Actually Vulnerable": clf.get("false_negatives", 0),
                            "Actually Safe": clf.get("true_negatives", 0),
                        },
                    ]
                    st.dataframe(matrix_data, use_container_width=True)

# ---------------------------------------------------------------------------
