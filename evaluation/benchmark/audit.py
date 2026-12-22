"""Produce a content-free manifest. Legacy annotations stay outside the review pipeline."""

import json
from collections import Counter
from difflib import SequenceMatcher
from hashlib import sha256
from itertools import combinations

from evaluation.benchmark.corpus import FROZEN, ROOT, digest, load, sources

PINS = {
    "vulnerable": "c26dd17043faa4c9801ee23bdd2e63d4174db9dde4b02fe4a4f2f88059240b72",
    "safe": "fb17bbbd877b36f4da6e843d846c41838f9f377ddef78545165a4d421e574d22",
}


def legacy(groups: dict) -> tuple[dict, dict, dict]:
    cases: dict = {}
    inputs: dict = {}
    labels: dict = {}
    ids = set()
    if groups.keys() != PINS.keys():
        raise ValueError("Missing group labels")
    for group in PINS:
        if not isinstance(groups[group], list) or not groups[group]:
            raise ValueError("Invalid group")
        for r in groups[group]:
            if (
                not isinstance(r, dict)
                or not all(
                    isinstance(r.get(k), str) and r[k].strip()
                    for k in ("id", "language", "description", "code")
                )
                or r["id"] in ids
                or r["language"] != "python"
            ):
                raise ValueError("Invalid or duplicate record")
            ids.add(r["id"])
            lines = r["code"].splitlines()
            positive = group == "vulnerable"
            coords = r.get("vulnerable_lines", [])
            if (
                not isinstance(coords, list)
                or bool(coords) != positive
                or any(type(n) is not int or not 1 <= n <= len(lines) for n in coords)
                or positive
                and not all(
                    isinstance(r.get(k), str) and r[k].strip()
                    for k in ("severity", "vulnerability_type")
                )
                or not positive
                and ("severity" in r or "vulnerability_type" in r)
            ):
                raise ValueError("Invalid annotation")
            key = "H" + digest(r["id"])[:12]
            if key in cases:
                raise ValueError("Identifier collision")
            cases[key] = dict(language="Python", split="historical", checksum=digest(r))
            inputs[key] = dict(
                input_diff={
                    "module.py": f"@@ -0,0 +1,{len(lines)} @@\n"
                    + "\n".join("+" + s for s in lines)
                },
                supporting_context={},
            )
            labels[key] = dict(
                positive=positive,
                category=r.get("vulnerability_type"),
                severity=r.get("severity"),
            )
    return (
        dict(version="historical-1", cases=cases, checksum=digest(PINS)),
        inputs,
        labels,
    )


def history() -> tuple[dict, dict, dict]:
    groups = {}
    for name, pin in PINS.items():
        raw = (ROOT.parent / "dataset" / f"{name}_snippets.json").read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError("Legacy checksum mismatch")
        groups[name] = json.loads(raw)
    return legacy(groups)


def audit(manifest: dict, inputs: dict, labels: dict) -> dict:
    records = {}
    codes = {}
    categories: Counter = Counter()
    severity: Counter = Counter()
    for k, m in manifest["cases"].items():
        code = sources(inputs[k])
        text = "\n".join(code.values())
        codes[k] = "".join(text.split())
        label = labels[k]
        refs = label.get("expected_findings", [])
        positive = label.get("positive", bool(refs))
        if label.get("severity"):
            severity[label["severity"]] += 1
            categories[label["category"]] += 1
        categories.update(r["category"] for r in refs)
        records[k] = dict(
            **{f: m[f] for f in ("language", "split", "checksum")},
            positive=positive,
            files=len(code),
            lines=len(text.splitlines()),
            source_bytes=len(text.encode()),
            diff_bytes=sum(len(p.encode()) for p in inputs[k]["input_diff"].values()),
        )
    near = []
    for a, b in combinations(codes, 2):
        if codes[a] == codes[b]:
            raise ValueError(f"Duplicate input {a} {b}")
        seq = SequenceMatcher(None, codes[a], codes[b], autojunk=False)
        if seq.quick_ratio() >= 0.9 and seq.ratio() >= 0.9:
            near.append([a, b])
    n = sum(r["positive"] for r in records.values())
    return dict(
        version=manifest["version"],
        checksum=manifest.get("checksum", FROZEN),
        total=len(records),
        positive=n,
        clean=len(records) - n,
        near=near,
        categories=categories,
        severity=severity or None,
        distributions={
            f: Counter(r[f] for r in records.values())
            for f in (
                "language",
                "split",
                "files",
                "lines",
                "source_bytes",
                "diff_bytes",
            )
        },
        excluded=[],
        records=records,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            dict(
                quality=audit(*load()), historical=audit(*history()), legacy_files=PINS
            ),
            indent=2,
        )
    )
