"""Run with python -m evaluation.benchmark. The default never calls a provider."""

import argparse
import asyncio
import json
import platform
import random
import re
from datetime import UTC, datetime
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from app.ai.cache import cache
from app.ai.config import Route
from app.core.config import Settings, get_settings
from app.review.prompt_builder import PROMPT_VERSION
from evaluation.benchmark.corpus import FROZEN, VERSION, digest, load
from evaluation.benchmark.pipeline import conventional, review
from evaluation.benchmark.report import export, save
from evaluation.benchmark.scoring import match


def options() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser()
    p.add_argument(
        "--mode",
        choices=[
            "offline",
            "mock",
            "baseline",
            "local",
            "live",
            "compare",
            "ablation",
            "queue",
        ],
        default="offline",
    )
    p.add_argument("--dataset", choices=["quality", "smoke"], default="quality")
    p.add_argument("--version", choices=[VERSION], default=VERSION)
    p.add_argument(
        "--split",
        choices=["all", "development", "validation", "held_out"],
        default="development",
    )
    p.add_argument(
        "--provider",
        choices=["mock", "openai", "nim", "anthropic", "ollama"],
        default="mock",
    )
    p.add_argument("--model", default="fixture-v1")
    p.add_argument("--compare", action="append", default=[], metavar="PROVIDER:MODEL")
    p.add_argument("--prompt-version", choices=[PROMPT_VERSION], default=PROMPT_VERSION)
    for flag in ("retrieval", "validation", "dedup"):
        p.add_argument("--" + flag, action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--cache", choices=["off", "paired"], default="off")
    p.add_argument("--limit", type=int)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--max-cost", type=float, default=0)
    p.add_argument("--timeout", type=float, default=45)
    p.add_argument("--output", type=Path, default=Path("evaluation/artifacts"))
    p.add_argument("--run-id", required=True)
    for flag in ("resume", "dry-run", "authorize-inference"):
        p.add_argument("--" + flag, action="store_true")
    return p


def plan_run(args: argparse.Namespace, manifest: dict, inputs: dict) -> dict:
    if (
        not re.fullmatch("[a-zA-Z0-9_-]{1,60}", args.run_id)
        or args.timeout <= 0
        or not isfinite(args.timeout)
        or not isfinite(args.max_cost)
        or args.max_cost < 0
        or (args.limit is not None and args.limit <= 0)
    ):
        raise ValueError("Invalid run parameters")
    cases = [
        key
        for key, meta in manifest["cases"].items()
        if (args.split == "all" or meta["split"] == args.split)
        and (args.dataset == "quality" or key in manifest["smoke"])
    ]
    random.Random(args.seed).shuffle(cases)
    cases = cases[: args.limit]
    if not cases:
        raise ValueError("No selected cases")
    mode = args.mode
    if (
        (mode == "local" and args.provider != "ollama")
        or (mode == "live" and args.provider not in ("openai", "anthropic", "nim"))
        or (
            mode in ("offline", "baseline", "mock", "queue") and args.provider != "mock"
        )
    ):
        raise ValueError("Mode and provider mismatch")
    if bool(args.compare) != (mode == "compare") or (
        args.cache != "off" and mode not in ("mock", "queue")
    ):
        raise ValueError("Invalid comparison or cache setting")
    choices = [(args.provider, args.model)]
    for spec in args.compare:
        provider, model = spec.split(":", 1)
        choices.append((provider, model))
    if len(set(choices)) != len(choices) or (
        mode == "compare" and args.provider == "mock"
    ):
        raise ValueError("Use distinct genuine models")
    configs = []
    estimate = 0
    upper: float | None = 0
    for i, (name, model) in enumerate(choices):
        if (
            name not in ("mock", "openai", "nim", "anthropic", "ollama")
            or not re.fullmatch(r"[\w.:/-]{1,120}", model)
            or (mode == "compare" and name == "mock")
            or (name != "mock" and model == "fixture-v1")
        ):
            raise ValueError("Specify an exact supported provider and model")
        route = Route(provider=name, model=model)
        endpoint = None
        if name != "mock":
            settings = get_settings()
            route = next(
                (
                    r
                    for r in settings.ai_routes
                    if (r.provider, r.model) == (name, model)
                ),
                route,
            )
            endpoint = digest(
                [settings.openai_base_url, settings.nim_base_url, settings.ollama_url]
            )
        variants = (
            ["B", "C", "D", "E"]
            if mode == "ablation"
            else (
                ["A"]
                if mode == "baseline"
                else (
                    ["cold", "warm"]
                    if args.cache == "paired"
                    else [f"model{i+1}"] if mode == "compare" else [mode]
                )
            )
        )
        for key in variants:
            ret, val, dup = (
                (key != "B", key in ("D", "E"), key == "E")
                if mode == "ablation"
                else (args.retrieval, args.validation, args.validation and args.dedup)
            )
            if args.cache != "off" and not val:
                raise ValueError("Raw outputs cannot be cached")
            if mode in ("offline", "baseline"):
                ret = val = dup = False
            requests = (
                0
                if mode in ("offline", "baseline")
                else sum(1 + len(inputs[c]["input_diff"]) for c in cases)
            )
            estimate += requests
            price = route.price
            if name not in ("mock", "ollama"):
                if not price or price.currency != "USD":
                    upper = None
                elif upper is not None:
                    upper += (
                        requests
                        * (
                            route.context * price.input_per_million
                            + 1500 * price.output_per_million
                        )
                        / 1e6
                    )
            configs.append(
                dict(
                    id=key,
                    provider=(
                        "ruff"
                        if mode == "baseline"
                        else "none" if mode == "offline" else name
                    ),
                    model=(
                        version("ruff")
                        if mode == "baseline"
                        else "integrity" if mode == "offline" else model
                    ),
                    retrieval=ret,
                    validation=val,
                    dedup=dup,
                    queue=mode == "queue",
                    cache=args.cache,
                    endpoint_digest=endpoint,
                    context=route.context,
                    enable_thinking=route.enable_thinking,
                    price=(
                        price.model_dump(mode="json", exclude={"source"})
                        if price
                        else None
                    ),
                )
            )
    root = Path(__file__).resolve().parents[2]
    revision = digest(
        {
            str(p.relative_to(root).as_posix()): p.read_text(encoding="utf8")
            for d in ("app", "evaluation/benchmark")
            for p in sorted((root / d).rglob("*.py"))
        }
    )
    return dict(
        run_id=args.run_id,
        mode=mode,
        dataset=args.dataset,
        version=VERSION,
        checksum=FROZEN,
        split=args.split,
        case_ids=cases,
        case_count=len(cases),
        seed=args.seed,
        prompt_version=PROMPT_VERSION,
        timeout=args.timeout,
        max_cost_usd=args.max_cost,
        configurations=configs,
        configuration_count=len(configs),
        request_ceiling=estimate,
        transmission="Frozen synthetic diffs, selected support and review prompts only",
        token_ceiling=estimate * max(c["context"] for c in configs),
        cost_ceiling_usd=upper,
        revision=revision,
        environment=dict(
            python=platform.python_version(),
            os=platform.system(),
            ruff=version("ruff"),
            openai=version("openai"),
        ),
        generation=dict(
            output_limit=1500,
            summary_temperature=0.2,
            inline_temperature=0.1,
            fallback=False,
            top_k=4,
        ),
    )


def isolated(config: dict, plan: dict) -> Settings:
    name = config["provider"]
    settings = Settings.model_construct()
    if name != "mock":
        source = get_settings()
        if name == "ollama" and urlsplit(source.ollama_url).hostname not in (
            "localhost",
            "127.0.0.1",
            "::1",
        ):
            raise ValueError("Use a loopback Ollama endpoint")
        for field in {
            "openai": ["openai_api_key", "openai_base_url"],
            "nim": ["nim_api_key", "nim_base_url"],
            "anthropic": ["anthropic_api_key"],
            "ollama": ["ollama_url"],
        }[name]:
            setattr(settings, field, getattr(source, field))
    settings.ai_routes = [
        Route.model_validate(
            {k: config[k] for k in ("provider", "model", "price", "context")}
            | {"enable_thinking": config.get("enable_thinking")}
        )
    ]
    settings.ai_timeout_seconds = plan["timeout"]
    settings.ai_cache_entries = 64 if config["cache"] == "paired" else 0
    return settings


async def run(args: argparse.Namespace) -> dict:
    manifest, inputs, labels = load()
    plan = plan_run(args, manifest, inputs)
    folder = args.output / args.run_id
    if args.dry_run:
        print(json.dumps(dict(plan, output=str(folder)), indent=2))
        return plan
    real = any(
        c["provider"] not in ("none", "ruff", "mock") for c in plan["configurations"]
    )
    if real and (
        not args.authorize_inference
        or plan["cost_ceiling_usd"] is None
        or plan["cost_ceiling_usd"] > args.max_cost
        or (
            any(c["provider"] != "ollama" for c in plan["configurations"])
            and args.max_cost <= 0
        )
    ):
        raise ValueError("Explicit authorization and sufficient priced budget required")
    if args.resume:
        saved = json.loads((folder / "plan.json").read_text(encoding="utf8"))
        if saved.get("fingerprint") != digest(plan) or any(
            saved.get(k) != v for k, v in plan.items()
        ):
            raise ValueError("Incompatible run")
        plan = saved
    else:
        folder.mkdir(exist_ok=False, parents=True)
        plan.update(timestamp=datetime.now(UTC).isoformat(), fingerprint=digest(plan))
        save(folder / "plan.json", plan)
    lock = folder / "active.lock"
    lock.touch(exist_ok=False)
    rows = []
    try:
        for key in plan["case_ids"]:
            cache.clear()
            for config in plan["configurations"]:
                name = config["id"]
                path = folder / f"{key}-{name}.json"
                if path.exists():
                    row = json.loads(path.read_text(encoding="utf8"))
                    if (row["case_id"], row["configuration"], row["fingerprint"]) != (
                        key,
                        name,
                        plan["fingerprint"],
                    ):
                        raise ValueError("Checkpoint mismatch")
                    rows.append(row)
                    continue
                if (
                    name == "warm"
                    and rows[-1]["case_id"] == key
                    and not cache.items
                    and rows[-1]["status"] == "success"
                ):
                    raise ValueError(
                        "Interrupted pair. Start a fresh mock run to rewarm."
                    )
                marker = path.with_suffix(".started")
                if marker.exists() and real:
                    raise ValueError(
                        "Uncertain external attempt. Reconcile before continuing."
                    )
                marker.touch()
                data = inputs[key]
                row = dict(
                    case_id=key,
                    configuration=name,
                    language=manifest["cases"][key]["language"],
                    fingerprint=plan["fingerprint"],
                    attempt=1,
                )
                if args.mode == "offline":
                    row.update(
                        status="success",
                        checks="manifest, checksums, groups and coordinates",
                    )
                elif args.mode == "baseline":
                    row.update(conventional(data))
                else:
                    with TemporaryDirectory() as directory:
                        row.update(
                            await review(
                                data, config, isolated(config, plan), Path(directory)
                            )
                        )
                if args.mode == "baseline" and row["status"] == "success":
                    row["eligible_rules"] = ["F401", "F601", "F841"]
                if row["status"] == "success" and "predictions" in row:
                    row.update(match(data, labels[key], row["predictions"]))
                save(path, row)
                rows.append(row)
        report = export(folder, plan, rows)
        print(folder / "report.md")
        return report
    finally:
        lock.unlink()


if __name__ == "__main__":
    try:
        asyncio.run(run(options().parse_args()))
    except (ValueError, OSError, KeyError) as exc:
        raise SystemExit(
            str(exc)
            if type(exc) is ValueError
            else "Check run path, lock, configuration and checkpoints"
        ) from None
