"""Compare archived conventional and review results without inference."""

import argparse
import json
from pathlib import Path

from evaluation.benchmark.scoring import summarize


def paired(baseline: dict, candidate: dict, variant: str) -> dict:
    a, b = baseline["plan"], candidate["plan"]
    if a["mode"] != "baseline" or any(
        a[k] != b[k]
        for k in ("dataset", "checksum", "version", "split", "case_ids", "revision")
    ):
        raise ValueError("Expected the same frozen selection and source revision")
    config = next((c for c in b["configurations"] if c["id"] == variant), None)
    if config is None or config["provider"] in ("none", "ruff"):
        raise ValueError("Choose a review configuration")

    def index(report: dict, key: str) -> dict:
        rows = [r for r in report["rows"] if r["configuration"] == key]
        by_id = {r["case_id"]: r for r in rows}
        if len(rows) != len(by_id) or set(by_id) != set(a["case_ids"]):
            raise ValueError("Incomplete or duplicated observations")
        return by_id

    left = index(baseline, "A")
    right = index(candidate, variant)
    common = [
        k
        for k in a["case_ids"]
        if "matches" in left[k]
        and "matches" in right[k]
        and left[k]["status"] == right[k]["status"] == "success"
    ]
    if not common:
        raise ValueError("No jointly scored changes")
    return dict(
        scope=(
            "mock mechanics only" if config["provider"] == "mock" else "matched subset"
        ),
        configuration=config,
        paired=common,
        excluded={
            k: [left[k]["status"], right[k]["status"]]
            for k in a["case_ids"]
            if k not in common
        },
        baseline=summarize([left[k] for k in common]),
        review=summarize([right[k] for k in common]),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("variant")
    args = parser.parse_args()
    print(
        json.dumps(
            paired(
                json.loads(args.baseline.read_text(encoding="utf8")),
                json.loads(args.candidate.read_text(encoding="utf8")),
                args.variant,
            ),
            indent=2,
        )
    )
