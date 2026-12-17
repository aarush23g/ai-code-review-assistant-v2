"""Run pytest against fresh loopback-only Docker services with volatile data."""

import os
import secrets
import subprocess as sp
import sys
import time

ids: list[str] = []


def launch(image: str, port: int, *args: str) -> str:
    cid = sp.check_output(
        ["docker", "run", "-d", "--rm", "-p", f"127.0.0.1::{port}", *args, image],
        text=True,
    ).strip()
    ids.append(cid)
    return (
        sp.check_output(["docker", "port", cid, str(port)], text=True)
        .strip()
        .split(":")[-1]
    )


if __name__ == "__main__":
    try:
        os.environ["POSTGRES_PASSWORD"] = secrets.token_hex(20)
        port = launch(
            "postgres:16-alpine",
            5432,
            "-e",
            "POSTGRES_PASSWORD",
            "--tmpfs",
            "/var/lib/postgresql/data",
        )
        os.environ["TEST_POSTGRES"] = (
            "postgresql://postgres:"
            + os.environ.pop("POSTGRES_PASSWORD")
            + "@127.0.0.1:"
            + port
            + "/postgres"
        )
        os.environ["TEST_REDIS"] = (
            "redis://127.0.0.1:"
            + launch("redis:8-alpine", 6379, "--tmpfs", "/data")
            + "/0"
        )
        for _ in range(30):
            if (
                sp.run(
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
                    stdout=sp.DEVNULL,
                ).returncode
                == 0
            ):
                break
            time.sleep(1)
        else:
            raise RuntimeError("PostgreSQL readiness timed out")
        sys.exit(
            sp.call([sys.executable, "-m", "pytest", "-q", "--tb=short", *sys.argv[1:]])
        )
    finally:
        for cid in ids:
            sp.run(["docker", "stop", "-t", "2", cid], stdout=sp.DEVNULL)
