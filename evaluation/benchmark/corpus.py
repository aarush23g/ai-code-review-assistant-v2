import json
from difflib import SequenceMatcher
from hashlib import sha256
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1] / "quality_v1"
VERSION = "1.0.0"
FROZEN = "57f233de752b7e385939f8805359bae27bfe7ea829d1a348fdab5df0a6d43f65"


def digest(obj: Any) -> str:
    return sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def sources(inp: dict) -> dict[str, str]:
    return {
        p: "\n".join(line[1:] for line in patch.splitlines()[1:])
        for p, patch in inp["input_diff"].items()
    }


def check_groups(items: list[tuple[str, str, str]]) -> None:
    for i, (group, split, code) in enumerate(items):
        for other, partition, text in items[:i]:
            if group == other and split != partition:
                raise ValueError("split leakage")
            if code == text or (
                group != other
                and SequenceMatcher(None, code, text, autojunk=False).ratio() >= 0.9
            ):
                raise ValueError("duplicate or related examples")


def unique(pairs: list) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def validate(data: dict, label: dict) -> None:
    patches = data.get("input_diff")
    findings = label.get("expected_findings")
    if (
        not isinstance(patches, dict)
        or not patches
        or not isinstance(findings, list)
        or not label.get("expected_behavior")
    ):
        raise ValueError("missing input or labels")
    for path, patch in patches.items():
        if not path or not isinstance(patch, str):
            raise ValueError("invalid file")
        lines = patch.splitlines()
        if (
            len(lines) < 2
            or lines[0] != f"@@ -0,0 +1,{len(lines)-1} @@"
            or not all(s.startswith("+") for s in lines[1:])
            or not sources(data)[path].strip()
        ):
            raise ValueError("empty or malformed diff")
    for r in findings:
        if (
            not isinstance(r, dict)
            or not r.get("category")
            or not isinstance(r.get("terms"), list)
            or not r["terms"]
            or not all(isinstance(x, str) and x.strip() for x in r["terms"])
        ):
            raise ValueError("invalid reference")
        loc = r.get("expected_location")
        if (
            not isinstance(loc, dict)
            or type(loc.get("line")) is not int
            or loc.get("filename") not in patches
        ):
            raise ValueError("invalid location")


def load() -> tuple[dict, dict, dict]:
    manifest, inputs, labels = (
        json.loads(
            (ROOT / f"{name}.json").read_text(encoding="utf8"), object_pairs_hook=unique
        )
        for name in ("manifest", "inputs", "annotations")
    )
    cases = manifest["cases"]
    if (
        digest(cases) != FROZEN
        or manifest["version"] != VERSION
        or manifest["seed"] != 42
        or manifest["smoke"] != ["Q01", "Q02", "Q03", "Q04"]
        or not cases.keys() == inputs.keys() == labels.keys()
    ):
        raise ValueError("manifest mismatch")
    groups = []
    for key, meta in cases.items():
        data, label = inputs[key], labels[key]
        if digest([data, label]) != meta["checksum"] or set(data) != {
            "input_diff",
            "supporting_context",
        }:
            raise ValueError("checksum mismatch")
        validate(data, label)
        code = sources(data)
        for issue in label["expected_findings"]:
            loc = issue["expected_location"]
            if not 1 <= loc["line"] <= len(code[loc["filename"]].splitlines()):
                raise ValueError("invalid reference")
        groups.append(
            (meta["group"], meta["split"], "".join("".join(code.values()).split()))
        )
    check_groups(groups)
    return manifest, inputs, labels
