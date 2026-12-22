"""Opt-in, loopback-only synthetic workloads and archive rehearsal."""

import argparse
import asyncio
import hashlib
import hmac
import json
import os
import platform
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
import uvicorn
from run_services import ids, launch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import Settings, get_settings
from app.storage.backup import Archive
from app.storage.jobs import Queue
from app.storage.maintenance import heartbeat
from app.storage.metrics_store import ReviewMetricsStore
from evaluation.benchmark.scoring import timing


def payload(n: int, secret: str) -> tuple[bytes, dict]:
    body = json.dumps(
        dict(
            action="synchronize",
            repository=dict(full_name="synthetic/demo"),
            installation=dict(id=1),
            pull_request=dict(number=n, head=dict(sha=f"{n:040x}")),
        )
    ).encode()
    return body, {
        "X-GitHub-Event": "pull_request",
        "X-Hub-Signature-256": "sha256="
        + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest(),
    }


def docker(*args: str) -> str:
    return (
        subprocess.check_output(
            ["docker", *args], timeout=30, stderr=subprocess.DEVNULL
        )
        .decode()
        .strip()
    )


def archive_check(target: str, out: Path) -> dict:
    store = ReviewMetricsStore(target)
    values = dict(
        repository="synthetic/demo",
        pull_number=3,
        status="completed",
        review_id="sample",
        total_tokens=12,
        ai={"calls": 1, "usage": {"total_tokens": 12}},
        findings=[
            dict(
                review_id="sample",
                finding_id="item",
                source_model="fixture",
                prompt_version="quality-2.3",
            )
        ],
    )
    old = store.record_review_run(values)
    store.feedback("sample", "item", {"category": "helpful"})
    arc = Archive(ids[0], "postgres")
    folder = arc.backup("postgres", out)
    db = arc.restore(folder)
    copy = ReviewMetricsStore(target.rsplit("/", 1)[0] + "/" + db)
    feedback = copy.feedback("sample", "item")
    assert feedback and feedback[0]["category"] == "helpful"
    assert copy.get_summary() == store.get_summary()
    assert arc.sql(
        db, "SELECT telemetry FROM ai_runs WHERE review_id='sample'"
    ) == arc.sql("postgres", "SELECT telemetry FROM ai_runs WHERE review_id='sample'")
    assert copy.record_review_run(values) > old
    return dict(
        restored=True,
        checksum_verified=True,
        insert=True,
        **json.loads((folder / "metadata.json").read_text(encoding="utf8")),
    )


async def load(settings: Settings) -> dict:
    from app import main, worker
    from app.schemas.webhook import PullRequestWebhookPayload

    async def synthetic(event: PullRequestWebhookPayload) -> str:
        assert event.repository.full_name == "synthetic/demo"
        await asyncio.sleep(0.002)
        return "completed"

    queue = Queue(settings.storage)
    workers = [Queue(settings.storage) for _ in range(4)]
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(main.app, access_log=False, log_level="error")
    )
    task = asyncio.create_task(server.serve(sockets=[listener]))
    report: dict = {"workloads": [], "recovery_seconds": {}}

    async def drain(q: Queue) -> None:
        while await worker.once(q):
            pass

    try:
        async with asyncio.timeout(30):
            while not server.started:
                if task.done():
                    await task
                await asyncio.sleep(0.05)
        async with httpx.AsyncClient(
            base_url=f"http://127.0.0.1:{port}", timeout=25, trust_env=False
        ) as api:

            async def post(n: int) -> tuple[int, str, float]:
                body, headers = payload(n, settings.github_webhook_secret)
                start = time.perf_counter()
                response = await api.post(
                    "/webhooks/github", content=body, headers=headers
                )
                return (
                    response.status_code,
                    response.headers.get("X-Job-ID", ""),
                    1000 * (time.perf_counter() - start),
                )

            async def ready() -> int:
                heartbeat(queue.db)
                return (await api.get("/ready")).status_code

            assert await ready() == 200
            with patch.object(worker, "process_background_review", synthetic):
                assert (await post(1))[0] == 202
                assert await worker.once(queue)
                for batch, (size, concurrency, identical) in enumerate(
                    [
                        (10, 10, False),
                        (25, 25, False),
                        (50, 50, False),
                        (10, 10, True),
                        (100, 25, False),
                    ],
                    1,
                ):
                    responses = []
                    start = time.perf_counter()
                    for offset in range(0, size, concurrency):
                        responses.extend(
                            await asyncio.gather(
                                *(
                                    post(batch * 1000 + (0 if identical else i))
                                    for i in range(offset, offset + concurrency)
                                )
                            )
                        )
                    ack = time.perf_counter() - start
                    keys = {key for code, key, _ in responses if code == 202}
                    if batch == 5:
                        lost = queue.claim(-1)
                        assert lost and lost["id"] in keys
                        t = time.perf_counter()
                        assert await worker.once(workers[0])
                        report["recovery_seconds"]["worker"] = time.perf_counter() - t
                    start_drain = time.perf_counter()
                    await asyncio.gather(*(drain(w) for w in workers))
                    drain_s = time.perf_counter() - start_drain
                    with queue.db.transaction() as session:
                        jobs = [
                            r
                            for r in session.execute(
                                "SELECT id,state,attempts,processing_ms FROM jobs"
                            )
                            if r["id"] in keys
                        ]
                    accepted = sum(r[0] == 202 for r in responses)
                    done = sum(r["state"] == "completed" for r in jobs)
                    assert (
                        done == len(keys) == (1 if identical else size)
                        and accepted == size
                    )
                    if batch == 5:
                        assert any(j["attempts"] == 2 for j in jobs)
                    report["workloads"].append(
                        dict(
                            size=size,
                            concurrency=concurrency,
                            workers=len(workers),
                            accepted=accepted,
                            rejected=size - accepted,
                            rate_limited=sum(r[0] == 429 for r in responses),
                            duplicates=accepted - len(keys),
                            completed=done,
                            failed=len(keys) - done,
                            ack_ms=timing([r[2] for r in responses]),
                            processing_ms=timing([r["processing_ms"] for r in jobs]),
                            ack_rps=size / ack,
                            drain_seconds=drain_s,
                            jobs_per_second=done / drain_s,
                            seconds=ack + drain_s,
                        )
                    )
                for name, cid in (("redis", ids[1]), ("postgres", ids[0])):
                    heartbeat(queue.db)
                    docker("pause", cid)
                    try:
                        assert (await api.get("/ready")).status_code == 503
                    finally:
                        docker("unpause", cid)
                    start = time.perf_counter()
                    async with asyncio.timeout(45):
                        while await ready() != 200:
                            await asyncio.sleep(0.2)
                    report["recovery_seconds"][name] = time.perf_counter() - start
    finally:
        server.should_exit = True
        await task
        listener.close()
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=("load", "backup", "all"))
    args = parser.parse_args()
    out = Path("snapshots") / ("rehearsal-" + uuid4().hex)
    out.mkdir(parents=True, mode=0o700)
    print(out, flush=True)
    try:
        password = secrets.token_hex(32)
        with patch.dict(os.environ, POSTGRES_PASSWORD=password):
            port = launch(
                "postgres:16-alpine",
                5432,
                "--memory",
                "512m",
                "--cpus",
                "2",
                "-e",
                "POSTGRES_PASSWORD",
                "--tmpfs",
                "/var/lib/postgresql/data",
            )
        redis = launch(
            "redis:8-alpine",
            6379,
            "--memory",
            "256m",
            "--cpus",
            "1",
            "--tmpfs",
            "/data",
        )
        for _ in range(60):
            if (
                subprocess.run(
                    [
                        "docker",
                        "exec",
                        ids[0],
                        "pg_isready",
                        "-h",
                        "127.0.0.1",
                        "-U",
                        "postgres",
                    ],
                    stdout=subprocess.DEVNULL,
                    timeout=10,
                ).returncode
                == 0
            ):
                break
            time.sleep(0.5)
        else:
            raise RuntimeError("PostgreSQL startup")
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.dict(Settings.model_config, env_file=None),
        ):
            get_settings.cache_clear()
            s = get_settings()
        s.github_webhook_secret = secrets.token_hex(32)
        s.durable_queue = True
        s.shared_cache = True
        s.allowed_repositories = ["synthetic/demo"]
        s.database_url = f"postgresql://postgres:{password}@127.0.0.1:{port}/postgres"
        s.redis_url = f"redis://127.0.0.1:{redis}/0"
        s.log_level = "WARNING"
        report: dict = dict(
            python=platform.python_version(),
            platform=platform.system(),
            postgres=docker("exec", ids[0], "postgres", "--version"),
            redis=docker("exec", ids[1], "redis-server", "--version"),
            scope="Synthetic queue and HTTP only",
        )
        if args.scenario != "backup":

            async def bounded() -> dict:
                async with asyncio.timeout(420):
                    return await load(s)

            report.update(asyncio.run(bounded()))
        if args.scenario != "load":
            report.update(backup=archive_check(s.storage, out))
        content = json.dumps(report, indent=2)
        (out / "results.json").write_text(content, encoding="utf8")
        (out / "results.md").write_text(
            "# Loopback fixture rehearsal\n\n~~~json\n" + content + "\n~~~\n",
            encoding="utf8",
        )
        print("Rehearsal passed")
    finally:
        for cid in ids:
            docker("stop", "-t", "2", cid)


if __name__ == "__main__":
    main()
