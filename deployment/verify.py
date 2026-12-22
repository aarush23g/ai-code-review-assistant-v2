"""Run a fresh private production-mode stack without loading the developer .env."""

import os
import secrets
import socket
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path


def port() -> str:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return str(s.getsockname()[1])


def main() -> None:
    project = "verify" + secrets.token_hex(6)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "synthetic.env"
        path.write_text(
            "WEBHOOK_ENABLED=false\nPUBLISH_REVIEWS=false\n", encoding="ascii"
        )
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("COMPOSE_", "DOCKER_HOST", "DOCKER_CONTEXT"))
        }
        env.update(
            POSTGRES_PASSWORD=secrets.token_hex(32),
            API_PORT=port(),
            DASHBOARD_PORT=port(),
            BACKEND_ENV_FILE=path.as_posix(),
        )

        def compose(*args: str) -> str:
            return subprocess.check_output(
                [
                    "docker",
                    "compose",
                    "-p",
                    project,
                    "--env-file",
                    str(path),
                    "-f",
                    "docker-compose.yml",
                    *args,
                ],
                env=env,
                text=True,
                timeout=420,
            ).strip()

        print("Project", project, flush=True)
        compose("config", "--quiet")
        compose("build", "--build-arg", "PIP_NO_INDEX=1")
        try:
            compose("up", "--no-build", "-d", "--wait", "--wait-timeout", "120")

            def probe(service: str, endpoint: str, code: int) -> None:
                try:
                    with urllib.request.urlopen(
                        "http://127.0.0.1:" + env[service] + endpoint, timeout=8
                    ) as r:
                        actual = r.status
                except urllib.error.HTTPError as exc:
                    actual = exc.code
                print(endpoint, actual)
                if actual != code:
                    raise RuntimeError("Health mismatch")

            probe("API_PORT", "/health", 200)
            probe("API_PORT", "/ready", 200)
            probe("API_PORT", "/metrics", 401)
            probe("DASHBOARD_PORT", "/_stcore/health", 200)
            for service in ("app", "worker", "dashboard"):
                if compose("exec", "-T", service, "id", "-u") != "10001":
                    raise RuntimeError("Unexpected UID")
            compose("exec", "-T", "worker", "python", "-m", "app.worker_health")
            print(compose("exec", "-T", "redis", "redis-cli", "ping"))

            def query(sql: str) -> str:
                return compose(
                    "exec",
                    "-T",
                    "postgres",
                    "psql",
                    "-U",
                    "review",
                    "-d",
                    "reviews",
                    "-Atc",
                    sql,
                )

            query("CREATE TABLE smoke(id integer); INSERT INTO smoke VALUES (42)")
            compose("stop", "worker", "app", "dashboard")
            if compose("ps", "-a", "--format", "{{.ExitCode}}", "worker") != "0":
                raise RuntimeError("Worker exit")
            compose("restart", "postgres", "redis")
            compose("up", "--no-build", "-d", "--wait", "--wait-timeout", "120")
            if query("SELECT id FROM smoke") != "42":
                raise RuntimeError("Persistence mismatch")
            probe("API_PORT", "/ready", 200)
            print("Verified persistence and restart")
            if os.getenv("HOLD_STACK") == "1":
                print(
                    "Loopback API and dashboard ports",
                    env["API_PORT"],
                    env["DASHBOARD_PORT"],
                )
                input("Press Enter to stop this disposable stack.")
        finally:
            compose("down", "--timeout", "30")


if __name__ == "__main__":
    main()
