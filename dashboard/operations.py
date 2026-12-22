"""Shared, read-only review views. Never cache authenticated responses."""

import re
from collections import Counter, defaultdict
from statistics import mean
from typing import Any

import httpx
import pandas as pd
import streamlit as st

NA = "Unavailable"


def display(value: Any) -> str:
    if value is None:
        return NA
    if isinstance(value, float):
        return f"{value:,.2f}"
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def cards(**values: Any) -> None:
    for col, (label, value) in zip(
        st.columns(len(values)), values.items(), strict=True
    ):
        col.metric(label.replace("_", " "), display(value))


def table(rows: list[dict], empty: str) -> None:
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.info(empty)


def total(rows: list[dict], key: str) -> Any:
    if not rows or any(r.get(key) is None for r in rows):
        return None
    return sum(r[key] for r in rows)


def models(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        for event in row.get("models") or []:
            tier = {
                "nvidia_build_free": "NVIDIA Build prototype",
                "commercial": "Commercial",
            }.get(event.get("tier"), NA)
            groups[
                event.get("provider"), event.get("model"), tier, event.get("currency")
            ].append(event)
    result = []
    for (provider, model, basis, currency), events in groups.items():
        usage = [e.get("usage") or {} for e in events]
        durations = [
            e["duration_ms"] for e in events if e.get("duration_ms") is not None
        ]
        failed = total(events, "failed")
        cost = total(events, "cost")
        result.append(
            dict(
                Provider=provider,
                Model=model,
                Basis=basis,
                Currency=currency,
                Cost=NA if cost is None else format(cost, ".10g"),
                Calls=len(events),
                Successful=len(events) - failed if failed is not None else None,
                Failed=failed,
                Input=total(usage, "prompt_tokens"),
                Completion=total(usage, "completion_tokens"),
                Reasoning=total(usage, "reasoning_tokens"),
                Tokens=total(usage, "total_tokens"),
                Mean_ms=mean(durations) if durations else None,
            )
        )
    return result


def filter_rows(
    rows: list[dict], statuses: list[str], pr: str, model: str, dates: tuple = ()
) -> list[dict]:
    return [
        r
        for r in rows
        if (not statuses or r.get("status") in statuses)
        and (not pr or str(r.get("pull_number")) == pr)
        and (
            not model
            or model
            in [r.get("model"), *[e.get("model") for e in r.get("models") or []]]
        )
        and (
            len(dates) != 2
            or str(dates[0]) <= str(r.get("created_at"))[:10] <= str(dates[1])
        )
    ]


def breakdown(values: Counter, title: str) -> None:
    if values:
        st.caption(title)
        st.bar_chart(
            pd.Series(dict(sorted(values.items())), name="Reviews"), height=175
        )


def history(rows: list[dict]) -> None:
    if not rows:
        st.info("No reviews recorded.")
        return
    a, b, c, d = st.columns(4)
    statuses = a.multiselect("Status", sorted({r["status"] for r in rows}))
    pr = b.text_input("Pull request", placeholder="Any number").strip()
    names = {e.get("model") for r in rows for e in (r.get("models") or [])}
    names.update(r.get("model") for r in rows)
    model = c.selectbox(
        "Model",
        ["", *sorted(n for n in names if n)],
        format_func=lambda x: x or "All models",
    )
    dates = d.date_input("Date range", value=(), format="YYYY-MM-DD")
    matches = filter_rows(
        rows, statuses, pr, model, dates if isinstance(dates, tuple) else ()
    )
    st.caption(
        f"{len(matches)} of {len(rows)} reviews on this page. Filters apply to history only."
    )
    if not matches:
        st.info("No matches. Clear a filter or widen the dates.")
        return
    partial = sum(r["status"] == "partial" for r in matches)
    if partial:
        st.warning(f"{partial} partial reviews have incomplete inline analysis.")
    left, right = st.columns(2)
    with left:
        breakdown(
            Counter(str(r["created_at"])[:10] for r in matches if r.get("created_at")),
            "Daily activity",
        )
    with right:
        breakdown(Counter(r["status"] for r in matches), "Review outcomes")
    keys = "id repository pull_number status created_at model summary_issue_count inline_finding_count total_tokens duration_ms".split()
    table([{k: r.get(k) for k in keys} for r in matches], "No reviews.")
    index = st.selectbox(
        "Review details",
        range(len(matches)),
        format_func=lambda i: f"Run {matches[i]['id']} / PR {matches[i]['pull_number']}",
    )
    r = matches[index]
    cards(
        Summary_issues=r.get("summary_issue_count"),
        Inline_findings=r.get("inline_finding_count"),
        Rejected=r.get("rejected"),
        Evidence_rejection=(
            NA
            if r.get("evidence_rejection_rate") is None
            else f"{r['evidence_rejection_rate']:.1%}"
        ),
    )
    if (
        r["status"] == "completed"
        and r.get("summary_issue_count") == r.get("inline_finding_count") == 0
    ):
        st.info("Completed with no recorded findings.")
    if r.get("head_sha"):
        st.text("Reviewed commit  " + str(r["head_sha"]))
    failures = Counter(
        category(r.get("reason"))
        for r in matches
        if r["status"] in ("failed", "partial")
    )
    breakdown(failures, "Failure and partial categories")
    with st.expander("Review diagnostics"):
        st.json(
            {
                k: r.get(k)
                for k in (
                    "id",
                    "status",
                    "strategy",
                    "mode",
                    "chunk_count",
                    "file_count",
                    "inline_comment_count",
                    "prompt_tokens",
                    "completion_tokens",
                    "total_tokens",
                )
            }
        )


def category(value: Any) -> str:
    return (
        value if isinstance(value, str) and re.fullmatch("[a-z_]{1,48}", value) else NA
    )


def render(data: dict[str, Any], local: bool = False) -> None:
    summary = data["summary"]
    rows = data["reviews"]
    outcomes = data.get("outcomes", [])
    counts = {x["status"]: x["total"] for x in outcomes}
    st.caption(
        "Local selection across retained history"
        if local
        else "Repository totals across retained history"
    )
    cards(
        Reviews=summary["reviews"],
        **{
            s.title(): counts.get(s, 0) if outcomes or not summary["reviews"] else None
            for s in ("completed", "partial", "failed")
        },
    )
    cards(
        Summary_issues=total(outcomes, "issues"),
        Inline_findings=total(outcomes, "findings"),
        Reported_tokens=summary.get("tokens"),
        Mean_ms=summary.get("latency_ms"),
    )
    st.caption(
        f"Reviews with recorded token totals · {display(total(outcomes,'usage_known'))}. Missing usage stays unknown."
    )
    if outcomes:
        with st.expander("All retained outcomes"):
            st.table(outcomes)
    if not local:
        st.caption(
            "History and request metrics cover the latest page of up to 100 reviews."
        )
    tabs = st.tabs(
        ["History", "Models and cost"] + ([] if local else ["Feedback", "Queue"])
    )
    with tabs[0]:
        history(rows)
    with tabs[1]:
        usage = [r.get("usage") or {} for r in rows]
        cards(
            Calls=total(usage, "calls"),
            Reported_failures=total(usage, "failed_requests"),
            Cache_hits=total(usage, "cache_hits"),
            Cache_misses=total(usage, "cache_misses"),
        )
        st.caption(
            "Grouped by provider, model, pricing basis and currency. Zero reflects configured rates or recorded usage. Billing is unverified. Blank fields are unavailable. Reasoning is included in completion when reported."
        )
        groups = models(rows)
        table(groups, "No inference measurements.")
        if not any(r["Cost"] != NA for r in groups):
            st.info("No complete cost measurements.")
        if groups:
            st.bar_chart(pd.DataFrame(groups), x="Model", y="Calls", height=180)
    if local:
        return
    with tabs[2]:
        table(
            [
                {k: r.get(k) for k in ("category", "total")}
                for r in data.get("feedback", [])
            ],
            "No developer feedback.",
        )
    with tabs[3]:
        health = data.get("operational", {})
        cards(
            Heartbeat_age_s=health.get("heartbeat_age_seconds"),
            Oldest_pending_s=health.get("oldest_pending_seconds"),
            Expired_leases=health.get("expired"),
            Mean_attempt_ms=health.get("mean_attempt_ms"),
        )
        st.caption(
            "Fleet heartbeat is shared. Queue counts and recent attempts belong to this repository."
        )
        table(data.get("queue", []), "No jobs recorded.")
        table(
            [
                {
                    k: r.get(k)
                    for k in (
                        "id",
                        "pr",
                        "state",
                        "attempts",
                        "stage",
                        "processing_ms",
                        "updated",
                    )
                }
                | {"category": category(r.get("error"))}
                for r in data.get("jobs", [])
            ],
            "No job history.",
        )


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
        st.info("Enter a repository and your scoped dashboard access token.")
        return
    try:
        with (
            st.spinner("Checking repository access"),
            httpx.Client(base_url=url, timeout=6, trust_env=False) as api,
        ):
            response = api.get(
                f"/repos/{repo}/reviews", headers={"Authorization": "Bearer " + token}
            )
            response.raise_for_status()
            data = response.json()
            ready = api.get("/ready").status_code == 200
    except (httpx.HTTPError, ValueError):
        st.warning("Repository unavailable. Check access and service status.")
        return
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("reviews"), list)
        or not isinstance(data.get("summary"), dict)
        or "reviews" not in data["summary"]
    ):
        st.warning("Incomplete repository response. Refresh after checking the API.")
        return
    st.text(repo)
    st.sidebar.metric("System health", "Ready" if ready else "Unavailable")
    render(data)
