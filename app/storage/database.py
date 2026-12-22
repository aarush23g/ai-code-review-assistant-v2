"""Transactional DB-API adapter and ordered, forward-only migrations."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

MIGRATIONS = [
    """
CREATE TABLE IF NOT EXISTS review_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repository TEXT NOT NULL,
    pull_number INTEGER NOT NULL,
    status TEXT NOT NULL,
    strategy TEXT,
    mode TEXT,
    reason TEXT,
    file_count INTEGER DEFAULT 0,
    reviewable_file_count INTEGER DEFAULT 0,
    chunk_count INTEGER DEFAULT 0,
    summary_issue_count INTEGER DEFAULT 0,
    inline_finding_count INTEGER DEFAULT 0,
    inline_comment_count INTEGER DEFAULT 0,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    total_tokens INTEGER,
    duration_ms REAL,
    model TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_runs (
    run_id INTEGER PRIMARY KEY, review_id TEXT NOT NULL, telemetry TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS finding_metadata (
    review_id TEXT, finding_id TEXT, model TEXT, prompt_version TEXT,
    PRIMARY KEY(review_id, finding_id)
);
CREATE TABLE IF NOT EXISTS finding_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT, review_id TEXT, finding_id TEXT, category TEXT,
    explanation TEXT, created_at TEXT, model TEXT, prompt_version TEXT
);
""",
    """ALTER TABLE finding_feedback ADD COLUMN actor TEXT; CREATE INDEX runs_repo ON review_runs(repository,id); CREATE INDEX ai_review ON ai_runs(review_id);""",
    """CREATE TABLE jobs(id TEXT PRIMARY KEY,repository TEXT NOT NULL,pr BIGINT NOT NULL,installation BIGINT NOT NULL,action TEXT NOT NULL,request_id TEXT NOT NULL,state TEXT NOT NULL,attempts INTEGER NOT NULL,max_attempts INTEGER NOT NULL,due REAL NOT NULL,updated REAL NOT NULL,error TEXT);
    CREATE INDEX jobs_due ON jobs(state,due);""",
    "CREATE TABLE worker_health(id INTEGER PRIMARY KEY,seen REAL NOT NULL);",
    """ALTER TABLE jobs ADD COLUMN head_sha TEXT;
    ALTER TABLE jobs ADD COLUMN owner TEXT;
    ALTER TABLE jobs ADD COLUMN stage TEXT;
    ALTER TABLE jobs ADD COLUMN created REAL;
    ALTER TABLE jobs ADD COLUMN processing_ms REAL;
    CREATE TABLE publications(review_id TEXT PRIMARY KEY,state TEXT NOT NULL,updated REAL NOT NULL);
    CREATE TABLE job_events(job_id TEXT NOT NULL,attempt INTEGER NOT NULL,state TEXT NOT NULL,detail TEXT,created REAL NOT NULL);
    CREATE INDEX job_history ON job_events(job_id,created);""",
]


class Session:
    def __init__(self, connection: Any, postgres: bool):
        self.connection = connection
        self.postgres = postgres

    def execute(self, statement: str, params: tuple = ()) -> Any:
        if self.postgres:
            statement = statement.replace("?", "%s")
        return self.connection.execute(statement, params)


class Database:
    def __init__(self, target: str):
        self.target = target
        self.postgres = target.startswith(("postgresql://", "postgres://"))
        if not self.postgres:
            if "://" in target or not target:
                raise ValueError("Invalid database configuration")
            Path(target).parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def transaction(self, write: bool = False) -> Iterator[Session]:
        conn: Any
        if self.postgres:
            conn = psycopg.connect(
                self.target,
                row_factory=dict_row,
                connect_timeout=4,
                options="-c statement_timeout=30000",
            )
        else:
            conn = sqlite3.connect(self.target, timeout=10)
            conn.row_factory = sqlite3.Row
        try:
            if not self.postgres:
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield Session(conn, self.postgres)
            conn.commit()
        finally:
            conn.close()

    def migrate(self) -> None:
        with self.transaction(True) as db:
            if db.postgres:
                db.execute("SELECT pg_advisory_xact_lock(8400321)")
            db.execute(
                "CREATE TABLE IF NOT EXISTS schema_versions(version INTEGER PRIMARY KEY)"
            )
            versions = [
                r["version"]
                for r in db.execute(
                    "SELECT version FROM schema_versions ORDER BY version"
                )
            ]
            if versions != list(range(1, len(versions) + 1)) or len(versions) > len(
                MIGRATIONS
            ):
                raise ValueError("Incompatible database version")
            for version, script in enumerate(MIGRATIONS, 1):
                if version in versions:
                    continue
                if db.postgres:
                    script = (
                        script.replace(
                            "INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY"
                        )
                        .replace("run_id INTEGER", "run_id BIGINT")
                        .replace(" REAL", " DOUBLE PRECISION")
                    )
                for statement in script.split(";"):
                    if statement.strip():
                        db.execute(statement)
                db.execute("INSERT INTO schema_versions VALUES(?)", (version,))
