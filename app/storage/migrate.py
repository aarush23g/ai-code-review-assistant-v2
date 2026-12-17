"""Copy a frozen Phase 2 SQLite backup to a fresh target."""

import sqlite3
from contextlib import closing
from pathlib import Path

from app.core.config import get_settings
from app.storage.database import Database

TABLES = {
    "review_runs": "id",
    "ai_runs": "run_id",
    "finding_metadata": "review_id,finding_id",
    "finding_feedback": "id",
}


def transfer(source: Path, target: str) -> dict[str, int]:
    database = Database(target)
    if not database.postgres and source.resolve() == Path(target).resolve():
        raise ValueError("Separate target required")
    with closing(
        sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
    ) as old:
        old.execute("BEGIN")
        if old.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Invalid backup")
        database.migrate()
        counts = {}
        with database.transaction(True) as db:
            for table, order in TABLES.items():
                if db.postgres:
                    db.execute(f"LOCK TABLE {table} IN EXCLUSIVE MODE")
                if db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                    raise ValueError("Target must be empty")
                columns = [c[1] for c in old.execute(f"PRAGMA table_info({table})")]
                if not columns or not all(
                    c.isascii() and c.isidentifier() for c in columns
                ):
                    raise ValueError("Unexpected source schema")
                fields = ",".join(columns)
                query = f"SELECT {fields} FROM {table} ORDER BY {order}"
                counts[table] = 0
                for row in old.execute(query):
                    db.execute(
                        f"INSERT INTO {table} ({fields}) VALUES ({','.join('?' for _ in row)})",
                        row,
                    )
                    counts[table] += 1
                if (
                    counts[table]
                    != db.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]
                ):
                    raise ValueError("Count mismatch")
                for before, after in zip(
                    old.execute(query), db.execute(query), strict=True
                ):
                    if before != tuple(after[c] for c in columns):
                        raise ValueError("Content mismatch")
                if order == "id" and db.postgres and counts[table]:
                    db.execute(
                        f"SELECT setval(pg_get_serial_sequence('{table}','id'),MAX(id)) FROM {table}"
                    )
            for join in (
                "ai_runs a LEFT JOIN review_runs r ON r.id=a.run_id WHERE r.id IS NULL",
                "finding_metadata m LEFT JOIN ai_runs a USING(review_id) WHERE a.run_id IS NULL",
                "finding_feedback f LEFT JOIN finding_metadata m USING(review_id,finding_id) WHERE m.model IS NULL AND m.review_id IS NULL",
            ):
                if db.execute("SELECT 1 FROM " + join + " LIMIT 1").fetchone():
                    raise ValueError("Broken relationship")
    return counts


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--from-sqlite", type=Path)
    args = parser.parse_args()
    target = get_settings().storage
    if args.from_sqlite:
        print(transfer(args.from_sqlite, target))
    else:
        Database(target).migrate()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit(
            "Migration failed. Verify schema, database access and backup."
        ) from None
