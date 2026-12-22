"""Offline, read-only checkpoint reconciliation. Never imports inference clients."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from evaluation.benchmark.corpus import digest, unique
from evaluation.benchmark.report import save
from evaluation.benchmark.scoring import summarize

VARIABLE = {
    "fingerprint",
    "timestamp",
    "run_id",
    "reproduce",
    "case_ids",
    "case_count",
    "request_ceiling",
    "token_ceiling",
    "max_tokens",
    "max_requests",
    "cost_ceiling_usd",
}


def checked(name: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", name):
        raise ValueError("Invalid identifier")
    return name


def read(path: Path) -> dict:
    if path.is_symlink() or path.resolve().parent != path.parent.resolve():
        raise ValueError("Unsafe artifact")
    try:
        value = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)
    except (ValueError, OSError) as e:
        raise ValueError(
            "Unreadable artifact " + path.name + " (" + type(e).__name__ + ")"
        ) from None
    if not isinstance(value, dict):
        raise ValueError("Object required")
    return value


def inspect_runs(root: Path, names: list[str]) -> dict:
    settings: dict | None = None
    sources = []
    rows: dict[tuple[str, str], dict] = {}
    uncertain: set[tuple[str, str]] = set()
    cases: set[str] = set()
    configs: list[str] = []
    for name in names:
        folder = root / checked(name)
        if folder.resolve() != root.resolve() / name:
            raise ValueError("Unsafe source folder")
        plan = read(folder / "plan.json")
        if (
            plan["run_id"] != name
            or digest(
                {k: v for k, v in plan.items() if k not in ("timestamp", "fingerprint")}
            )
            != plan["fingerprint"]
        ):
            raise ValueError("Plan fingerprint mismatch")
        common = {k: v for k, v in plan.items() if k not in VARIABLE}
        if settings is not None and settings != common:
            raise ValueError("Incompatible source settings or revision")
        settings = common
        configs = [checked(c["id"]) for c in plan["configurations"]]
        ids = plan["case_ids"]
        if (
            len(set(ids)) != len(ids)
            or len(set(configs)) != len(configs)
            or len(ids) != plan["case_count"]
        ):
            raise ValueError("Invalid plan selection")
        cases.update(ids)
        counts: Counter = Counter()
        for case in ids:
            for key in configs:
                pair = checked(case), key
                file = folder / f"{case}-{key}.json"
                if not file.exists():
                    if (
                        file.with_suffix(".started").exists()
                        or file.with_suffix(".part").exists()
                    ):
                        if pair in rows or pair in uncertain:
                            raise ValueError("Overlapping uncertain execution")
                        uncertain.add(pair)
                        counts["uncertain"] += 1
                    else:
                        counts["untouched"] += 1
                    continue
                row = read(file)
                if row.pop("checkpoint_digest", None) != digest(row) or (
                    row["case_id"],
                    row["configuration"],
                    row["fingerprint"],
                ) != (case, key, plan["fingerprint"]):
                    raise ValueError("Checkpoint mismatch " + file.name)
                if pair in rows or pair in uncertain:
                    raise ValueError("Duplicate execution or uncertain overlap")
                rows[pair] = row
                counts[row["status"]] += 1
        sources.append(
            dict(
                run_id=name,
                fingerprint=plan["fingerprint"],
                states=counts,
                lock=(folder / "active.lock").exists(),
            )
        )
    complete = sorted(
        k
        for k in cases
        if all(
            rows.get((k, c), {}).get("status") == "success" and "binary" in rows[k, c]
            for c in configs
        )
    )
    states = {
        k: {
            c: (
                rows[k, c]["status"]
                if (k, c) in rows
                else "uncertain" if (k, c) in uncertain else "untouched"
            )
            for c in configs
        }
        for k in sorted(cases)
    }
    totals = summarize(list(rows.values()))
    return dict(
        kind="derived offline inspection",
        sources=sources,
        states=states,
        planned=len(cases) * len(configs),
        saved=len(rows),
        counts=Counter(v for state in states.values() for v in state.values()),
        recorded_calls=totals["calls"],
        recorded_tokens=totals["tokens"]["total_tokens"],
        recorded_cost=totals["cost"],
        total_tokens=None if uncertain else totals["tokens"]["total_tokens"],
        total_cost=None if uncertain else totals["cost"],
        comparable=complete,
        paired_cases={
            c: summarize([rows[k, c] for k in complete])["cases"] for c in configs
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--derive")
    args = parser.parse_args()
    root = Path("evaluation/artifacts")
    result = inspect_runs(root, args.runs)
    if args.derive:
        folder = root / checked(args.derive)
        folder.mkdir(exist_ok=False)
        save(folder / "derived.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, TypeError) as exc:
        raise SystemExit(
            "Inspection stopped: "
            + (str(exc) if type(exc) is ValueError else type(exc).__name__)
        ) from None
