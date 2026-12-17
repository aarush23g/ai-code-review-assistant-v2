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


def load() -> tuple[dict, dict, dict]:
    manifest, inputs, labels = (
        json.loads((ROOT / f"{name}.json").read_text(encoding="utf8"))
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
