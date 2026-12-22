"""PostgreSQL custom archives via local Docker. Only restore to new databases."""

import argparse
import hashlib
import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.storage.database import MIGRATIONS

TABLES = (
    "schema_versions",
    "review_runs",
    "ai_runs",
    "finding_metadata",
    "finding_feedback",
    "jobs",
    "job_events",
    "publications",
    "worker_health",
)


def checksum(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Archive:
    def __init__(self, container: str, user: str):
        if not re.fullmatch("[a-f0-9]{12,64}", container) or not re.fullmatch(
            "[a-z][a-z0-9_]*", user
        ):
            raise ValueError("Use the local container ID and database role")
        self.prefix = ["docker", "exec", "-i", container]
        self.user = user

    def sql(self, db: str, query: str) -> str:
        return (
            subprocess.check_output(
                [
                    *self.prefix,
                    "psql",
                    "-XAt",
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-U",
                    self.user,
                    "-d",
                    db,
                    "-c",
                    query,
                ],
                stderr=subprocess.DEVNULL,
                timeout=90,
            )
            .decode()
            .strip()
        )

    def inventory(self, db: str) -> dict:
        if not re.fullmatch("[a-z][a-z0-9_]*", db):
            raise ValueError("Invalid database name")
        versions = self.sql(db, "select version from schema_versions order by version")
        if versions.splitlines() != [str(i + 1) for i in range(len(MIGRATIONS))]:
            raise ValueError("Schema mismatch")
        for join in (
            "ai_runs a LEFT JOIN review_runs r ON a.run_id=r.id WHERE r.id IS NULL",
            "finding_metadata m LEFT JOIN ai_runs a USING(review_id) WHERE a.run_id IS NULL",
            "finding_feedback f LEFT JOIN finding_metadata m USING(review_id,finding_id) WHERE m.review_id IS NULL",
            "job_events e LEFT JOIN jobs j ON j.id=e.job_id WHERE j.id IS NULL",
        ):
            if self.sql(db, "SELECT 1 FROM " + join + " LIMIT 1"):
                raise ValueError("Relationship mismatch")
        return {t: int(self.sql(db, "SELECT COUNT(*) FROM " + t)) for t in TABLES}

    def backup(self, db: str, directory: Path) -> Path:
        if (
            not directory.is_dir()
            or directory.is_symlink()
            or directory.resolve() != directory.absolute()
        ):
            raise ValueError("Use an existing dedicated backup directory")
        counts = self.inventory(db)
        folder = directory / ("backup-" + uuid4().hex)
        folder.mkdir(mode=0o700)
        path = folder / "store.dump"
        with path.open("xb") as out:
            subprocess.run(
                [*self.prefix, "pg_dump", "-Fc", "-U", self.user, "-d", db],
                stdout=out,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=900,
            )
        if counts != self.inventory(db):
            raise ValueError("Stop writers before backup")
        data = dict(
            utc=datetime.now(UTC).isoformat(),
            schema=len(MIGRATIONS),
            counts=counts,
            sha256=checksum(path),
        )
        (folder / "metadata.json").write_text(
            json.dumps(data, indent=2), encoding="utf8"
        )
        return folder

    def restore(self, folder: Path) -> str:
        path = folder / "store.dump"
        data = json.loads((folder / "metadata.json").read_text(encoding="utf8"))
        if data["schema"] != len(MIGRATIONS) or data["sha256"] != checksum(path):
            raise ValueError("Archive verification failed")
        db = "restore_" + uuid4().hex
        subprocess.run(
            [*self.prefix, "createdb", "-U", self.user, "-T", "template0", db],
            check=True,
            stderr=subprocess.DEVNULL,
            timeout=90,
        )
        with path.open("rb") as source:
            subprocess.run(
                [
                    *self.prefix,
                    "pg_restore",
                    "--single-transaction",
                    "--no-owner",
                    "--no-privileges",
                    "-U",
                    self.user,
                    "-d",
                    db,
                ],
                stdin=source,
                check=True,
                stderr=subprocess.DEVNULL,
                timeout=900,
            )
        if self.inventory(db) != data["counts"]:
            raise ValueError("Restored counts differ")
        return db


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("operation", choices=["backup", "restore"])
    p.add_argument("container")
    p.add_argument("path", type=Path)
    p.add_argument("--user", default="review")
    p.add_argument("--database", default="reviews")
    a = p.parse_args()
    archive = Archive(a.container, a.user)
    try:
        print(
            archive.backup(a.database, a.path)
            if a.operation == "backup"
            else archive.restore(a.path)
        )
    except Exception as exc:
        raise SystemExit(
            f"{a.operation} failed ({type(exc).__name__}). Check destination, schema, service and integrity."
        ) from None


if __name__ == "__main__":
    main()
