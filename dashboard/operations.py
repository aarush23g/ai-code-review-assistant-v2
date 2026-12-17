import re
from collections import Counter
from typing import Any

import httpx
import streamlit as st


def table(rows: list[dict], empty: str) -> None:
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.info(empty)


def render(data: dict[str, Any]) -> None:
    summary = data["summary"]
    runs = data["reviews"]
    columns = st.columns(3)
    columns[0].metric("Reviews", summary["reviews"])
    columns[1].metric(
        "Reported tokens",
        summary["tokens"] if summary["tokens"] is not None else "Unavailable",
    )
    latency = summary["latency_ms"]
    columns[2].metric(
        "Mean processing time",
        f"{latency:,.0f} ms" if latency is not None else "Unavailable",
    )
    history, models, feedback, jobs = st.tabs(
        ["History", "Models and cost", "Feedback", "Queue"]
    )
    with history:
        st.caption("Most recent 100 runs")
        table(
            [
                {
                    k: r[k]
                    for k in (
                        "id",
                        "created_at",
                        "pull_number",
                        "status",
                        "model",
                        "total_tokens",
                        "duration_ms",
                    )
                }
                for r in runs
            ],
            "No reviews recorded.",
        )
        if runs:
            index = st.selectbox(
                "Review details",
                range(len(runs)),
                format_func=lambda i: f"Run {runs[i]['id']} / PR {runs[i]['pull_number']}",
            )
            st.json(runs[index])
        st.subheader("Failed reviews by day")
        failures = Counter(
            r["created_at"][:10] for r in runs if r["status"] == "failed"
        )
        if failures:
            st.bar_chart(dict(sorted(failures.items())))
        else:
            st.info("No failed reviews in this page.")
    with models:
        st.caption(
            "Actual calls in the latest 100 reviews. Costs use configured rates. Missing usage or prices remain unknown."
        )
        groups: dict[tuple, list[dict]] = {}
        for run in runs:
            for event in run["models"]:
                groups.setdefault(
                    (event["provider"], event["model"], event["currency"]), []
                ).append(event)
        rows = []
        for (provider, model, currency), events in groups.items():
            tokens = [(event["usage"] or {}).get("total_tokens") for event in events]
            costs = [event["cost"] for event in events]
            durations = [
                event["duration_ms"]
                for event in events
                if event["duration_ms"] is not None
            ]
            rows.append(
                dict(
                    provider=provider,
                    model=model,
                    calls=len(events),
                    tokens=(
                        sum(int(x) for x in tokens if x is not None)
                        if None not in tokens
                        else None
                    ),
                    cost=(
                        sum(x for x in costs if x is not None)
                        if None not in costs
                        else None
                    ),
                    currency=currency,
                    mean_ms=sum(durations) / len(durations) if durations else None,
                )
            )
        table(rows, "No inference measurements.")
        if not any(row["cost"] is not None for row in rows):
            st.info("No complete cost measurements.")
    with feedback:
        table(data["feedback"], "No developer feedback.")
    with jobs:
        st.subheader("Queue totals")
        table(data["queue"], "No jobs recorded.")
        st.subheader("Recent jobs")
        table(data["jobs"], "No job history.")


def operations(url: str) -> None:
    st.title("Repository operations")
    repo = st.sidebar.text_input("Repository", placeholder="owner/name")
    token = st.sidebar.text_input("Access token", type="password")
    st.sidebar.button("Refresh")
    if (
        not token
        or not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+", repo)
        or repo.split("/")[1] in {".", ".."}
    ):
        st.info("Enter a repository and a personal access token.")
        return
    try:
        with httpx.Client(base_url=url, timeout=6, trust_env=False) as api:
            response = api.get(
                f"/repos/{repo}/reviews", headers={"Authorization": "Bearer " + token}
            )
            response.raise_for_status()
            data = response.json()
            st.sidebar.metric(
                "System health",
                "Ready" if api.get("/ready").status_code == 200 else "Unavailable",
            )
    except (httpx.HTTPError, ValueError):
        st.warning("Repository unavailable. Check access and service status.")
        return
    render(data)
