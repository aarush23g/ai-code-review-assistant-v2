"""Run with python -m evaluation.benchmark. The default never calls a provider."""

import argparse
import asyncio
import json
import os
import platform
import random
import re
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from datetime import UTC, datetime
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import urlsplit

from app.ai.cache import cache
from app.ai.config import Route
from app.ai.providers import configured
from app.core.config import Settings, get_settings
from app.review.prompt_builder import (
    COMPACT_VERSION,
    LEGACY_PROMPT_VERSION,
    PREVIOUS_PROMPT_VERSION,
    PROMPT_VERSION,
)
from evaluation.benchmark.audit import history
from evaluation.benchmark.corpus import FROZEN, VERSION, digest, load
from evaluation.benchmark.pipeline import conventional, review, worker_case
from evaluation.benchmark.report import export, save
from evaluation.benchmark.scoring import score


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
    p.add_argument(
        "--dataset", choices=["quality", "smoke", "historical"], default="quality"
    )
    p.add_argument("--version", choices=[VERSION, "historical-1"])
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
    p.add_argument(
        "--prompt-version",
        choices=[
            LEGACY_PROMPT_VERSION,
            PREVIOUS_PROMPT_VERSION,
            PROMPT_VERSION,
            COMPACT_VERSION,
        ],
        default=PROMPT_VERSION,
    )
    for flag in ("retrieval", "validation", "dedup"):
        p.add_argument("--" + flag, action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--cache", choices=["off", "paired"], default="off")
    p.add_argument(
        "--profile",
        choices=["custom", "baseline", "improved", "paired"],
        default="custom",
    )
    p.add_argument("--numbered", action=argparse.BooleanOptionalAction)
    p.add_argument("--case", action="append", default=[])
    p.add_argument("--concurrency", type=int, choices=range(1, 5), default=1)
    p.add_argument("--max-requests", type=int)
    p.add_argument("--max-tokens", type=int)
    p.add_argument("--limit", type=int)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--max-cost", type=float, default=0.0)
    p.add_argument("--timeout", type=float, default=45.0)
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
    if args.version and args.version != manifest["version"]:
        raise ValueError("Dataset version mismatch")
    if args.dataset == "historical" and (
        args.split != "all" or args.provider != "mock" or args.mode == "compare"
    ):
        raise ValueError("Historical inputs are offline only. Select --split all")
    if args.profile != "custom" and (
        args.mode not in ("mock", "live", "local")
        or args.cache != "off"
        or args.prompt_version != COMPACT_VERSION
    ):
        raise ValueError(
            "Profiles require quality-2.3, cache off and mock, local or live mode"
        )
    if args.numbered and args.prompt_version != COMPACT_VERSION:
        raise ValueError("Numbering requires quality-2.3")
    numbered = (
        args.numbered
        if args.numbered is not None
        else os.environ.get("CODESAVER_NUMBERED_DIFF") == "1"
        and args.prompt_version == COMPACT_VERSION
    )
    cases = [
        key
        for key, meta in manifest["cases"].items()
        if (args.split == "all" or meta["split"] == args.split)
        and (args.dataset != "smoke" or key in manifest["smoke"])
    ]
    if args.case:
        if not set(args.case) <= set(cases) or len(set(args.case)) != len(args.case):
            raise ValueError("Invalid case selection")
        cases = [k for k in cases if k in args.case]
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
            route.check_endpoint(settings.nim_base_url)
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
        if args.profile != "custom":
            variants = (
                ["baseline", "improved"] if args.profile == "paired" else [args.profile]
            )
        for key in variants:
            ret, val, dup = (
                (key != "B", key in ("D", "E"), key == "E")
                if mode == "ablation"
                else (args.retrieval, args.validation, args.validation and args.dedup)
            )
            use_rows = numbered
            if args.profile != "custom":
                ret = val = dup = use_rows = key == "improved"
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
            if name == "mock":
                basis = "not_applicable"
            elif name == "ollama":
                basis = "local"
            else:
                basis = price.tier if price else "unpriced"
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
                    representation="numbered-v1" if use_rows and requests else "raw",
                    schema_validation=val or key == "baseline",
                    retrieval=ret,
                    validation=val,
                    dedup=dup,
                    queue=mode == "queue",
                    cache=args.cache,
                    endpoint_digest=endpoint,
                    context=route.context,
                    enable_thinking=route.enable_thinking,
                    pricing_basis=basis,
                    price=(
                        price.model_dump(
                            mode="json",
                            exclude=set() if route.build_free else {"source"},
                        )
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
    tokens = estimate * max(c["context"] for c in configs)
    if (args.max_requests is not None and args.max_requests < estimate) or (
        args.max_tokens is not None and args.max_tokens < tokens
    ):
        raise ValueError("Plan exceeds request or token budget")
    command = [
        "python",
        "-m",
        "evaluation.benchmark",
        "--dry-run",
        "--run-id",
        args.run_id,
        "--split",
        args.split,
        "--dataset",
        args.dataset,
        "--version",
        manifest["version"],
        "--mode",
        args.mode,
        "--profile",
        args.profile,
        "--provider",
        args.provider,
        "--model",
        args.model,
        "--prompt-version",
        args.prompt_version,
        "--seed",
        str(args.seed),
        "--timeout",
        str(args.timeout),
        "--max-cost",
        str(args.max_cost),
        "--cache",
        args.cache,
        "--concurrency",
        str(args.concurrency),
    ]
    for flag, value in (
        ("retrieval", args.retrieval),
        ("dedup", args.dedup),
        ("validation", args.validation),
        ("numbered", numbered),
    ):
        command.append(("--" if value else "--no-") + flag)
    for option in ("limit", "max_requests", "max_tokens", "compare", "case"):
        arg = getattr(args, option)
        for item in arg if isinstance(arg, list) else [arg]:
            if item is not None:
                command.extend(["--" + option.replace("_", "-"), str(item)])
    return dict(
        reproduce=" ".join(command),
        profile=args.profile,
        concurrency=args.concurrency,
        max_requests=args.max_requests,
        max_tokens=args.max_tokens,
        run_id=args.run_id,
        mode=mode,
        dataset=args.dataset,
        version=manifest["version"],
        checksum=manifest.get("checksum", FROZEN),
        split=args.split,
        case_ids=cases,
        case_count=len(cases),
        seed=args.seed,
        prompt_version=args.prompt_version,
        timeout=args.timeout,
        max_cost_usd=args.max_cost,
        configurations=configs,
        configuration_count=len(configs),
        request_ceiling=estimate,
        transmission=(
            "Frozen synthetic diffs, selected support and review prompts only"
            if args.provider != "mock"
            else "No external transmission"
        ),
        token_ceiling=estimate * max(c["context"] for c in configs),
        cost_ceiling_usd=upper,
        revision=revision,
        environment=dict(
            python=platform.python_version(),
            os=platform.system(),
            ruff=version("ruff"),
            openai=version("openai"),
            pydantic=version("pydantic"),
            httpx=version("httpx"),
        ),
        generation=dict(
            output_limit=1500,
            summary_temperature=0.2,
            inline_temperature=0.1,
            fallback=False,
            top_k=4,
            min_confidence=Settings.model_construct().min_inline_comment_confidence,
            similarity=Settings.model_construct().ai_similarity,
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
    settings.ai_routes[0].check_endpoint(settings.nim_base_url)
    settings.ai_prompt_version = plan.get("prompt_version")
    settings.ai_timeout_seconds = plan["timeout"]
    settings.ai_cache_entries = 64 if config["cache"] == "paired" else 0
    return settings


async def run_case(
    args: argparse.Namespace,
    plan: dict,
    key: str,
    manifest: dict,
    inputs: dict,
    labels: dict,
) -> list[dict]:
    rows: list[dict] = []
    folder = args.output / args.run_id
    real = args.provider != "mock"
    if real:
        for cfg in plan["configurations"]:
            if cfg["endpoint_digest"] != digest(
                [
                    get_settings().openai_base_url,
                    get_settings().nim_base_url,
                    get_settings().ollama_url,
                ]
            ):
                raise ValueError("Provider settings changed")
    cache.clear()
    for config in plan["configurations"]:
        name = config["id"]
        path = folder / f"{key}-{name}.json"
        if path.is_symlink():
            raise ValueError("Unsafe checkpoint")
        if path.exists():
            row = json.loads(path.read_text(encoding="utf8"))
            if (row["case_id"], row["configuration"], row["fingerprint"]) != (
                key,
                name,
                plan["fingerprint"],
            ):
                raise ValueError("Checkpoint mismatch")
            checksum = row.pop("checkpoint_digest", None)
            if checksum != digest(row):
                raise ValueError("Checkpoint integrity mismatch")
            rows.append(row)
            continue
        if (
            name == "warm"
            and rows[-1]["case_id"] == key
            and not cache.items
            and rows[-1]["status"] == "success"
        ):
            raise ValueError("Interrupted pair. Start a fresh mock run to rewarm.")
        marker = path.with_suffix(".started")
        if marker.exists() and real:
            raise ValueError("Uncertain external attempt. Reconcile before continuing.")
        if real and path.with_suffix(".part").exists():
            raise ValueError("Incomplete checkpoint. Reconcile before continuing.")
        marker.touch(exist_ok=not real)
        data = inputs[key]
        row = dict(
            case_id=key,
            configuration=name,
            language=manifest["cases"][key]["language"],
            fingerprint=plan["fingerprint"],
            attempt=1,
        )
        try:
            if args.mode == "offline":
                row.update(status="success", checks="manifest, checksums and schema")
            elif args.mode == "baseline":
                row.update(conventional(data))
            else:
                with TemporaryDirectory() as directory:
                    row.update(
                        await review(
                            data, config, isolated(config, plan), Path(directory)
                        )
                    )
        except Exception as exc:
            row.update(
                status="failed",
                error="infrastructure_failure",
                failure_stage="pipeline",
                error_type=type(exc).__name__,
            )
        if args.mode == "baseline" and row["status"] == "success":
            row["eligible_rules"] = ["F401", "F601", "F841"]
        try:
            score(row, data, labels[key])
        except Exception as exc:
            raise ValueError(
                f"Scoring failed {key}-{name} ({type(exc).__name__}). Inspect started marker."
            ) from None
        try:
            save(path, dict(row, checkpoint_digest=digest(row)))
        except Exception as exc:
            raise ValueError(
                f"Checkpoint persistence failed {key}-{name} ({type(exc).__name__}). Inspect started marker."
            ) from None
        rows.append(row)
    return rows


async def run(args: argparse.Namespace) -> dict:
    manifest, inputs, labels = history() if args.dataset == "historical" else load()
    plan = plan_run(args, manifest, inputs)
    folder = args.output / args.run_id
    if args.dry_run:
        availability = {
            c["provider"]: (
                configured(getattr(get_settings(), c["provider"] + "_api_key", ""))
                if c["provider"] in ("nim", "openai", "anthropic")
                else None
            )
            for c in plan["configurations"]
        }
        print(
            json.dumps(
                dict(
                    plan,
                    output=str(folder),
                    credential_configured=availability,
                    planned_fingerprint=digest(plan),
                ),
                indent=2,
            )
        )
        return plan
    real = any(
        c["provider"] not in ("none", "ruff", "mock") for c in plan["configurations"]
    )
    if real and (
        not args.authorize_inference
        or plan["cost_ceiling_usd"] is None
        or plan["cost_ceiling_usd"] > args.max_cost
        or (
            args.max_cost == 0
            and (
                plan["cost_ceiling_usd"] != 0
                or any(
                    c["pricing_basis"] not in ("local", "nvidia_build_free")
                    for c in plan["configurations"]
                )
            )
        )
    ):
        raise ValueError("Explicit authorization and sufficient priced budget required")
    if real:
        for config in plan["configurations"]:
            if config["provider"] in ("openai", "anthropic", "nim") and not configured(
                getattr(get_settings(), config["provider"] + "_api_key")
            ):
                raise ValueError("Provider unavailable")
    if args.resume:
        if folder.resolve() != args.output.resolve() / args.run_id:
            raise ValueError("Unsafe resume location")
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
    start = perf_counter()
    rows = []
    try:
        width = args.concurrency
        with ExitStack() as stack:
            pool = (
                stack.enter_context(ProcessPoolExecutor(max_workers=width))
                if width > 1
                else None
            )
            for i in range(0, len(plan["case_ids"]), width):
                batch = [
                    (args, plan, key, manifest, inputs, labels)
                    for key in plan["case_ids"][i : i + width]
                ]
                if pool:
                    for result in await asyncio.gather(
                        *(
                            asyncio.get_running_loop().run_in_executor(
                                pool, worker_case, *job
                            )
                            for job in batch
                        )
                    ):
                        rows.extend(result)
                else:
                    rows.extend(await run_case(*batch[0]))
        try:
            report = export(folder, plan, rows, perf_counter() - start, args.resume)
        except Exception as exc:
            raise ValueError(
                f"Report export failed ({type(exc).__name__}). Verify saved checkpoints."
            ) from None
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
            else f"Plan or checkpoint read/lock failed ({type(exc).__name__}). Inspect the run with python -m evaluation.benchmark.recovery"
        ) from None
