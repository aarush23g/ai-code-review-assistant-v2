import os
import sqlite3
from contextlib import closing

import pytest

from app.core.config import Settings
from app.storage.database import MIGRATIONS
from app.storage.metrics_store import ReviewMetricsStore
from app.storage.migrate import transfer


def legacy(path):
    with closing(sqlite3.connect(path)) as c:
        c.executescript(MIGRATIONS[0])
        c.execute(
            "INSERT INTO review_runs(id,repository,pull_number,status,created_at,total_tokens) VALUES(7,'org/demo',3,'completed','2026',22)"
        )
        c.execute("""INSERT INTO ai_runs VALUES(7,'rid','{"calls":1}')""")
        c.execute("INSERT INTO finding_metadata VALUES('rid','fid','model','v1')")
        c.execute(
            "INSERT INTO finding_feedback VALUES(5,'rid','fid','accepted','ok','2026','model','v1')"
        )
        c.commit()


@pytest.mark.parametrize(
    "engine", ["sqlite"] + (["postgres"] if os.getenv("TEST_POSTGRES") else [])
)
def test_transfer(tmp_path, engine):
    source = tmp_path / "old.db"
    legacy(source)
    before = source.read_bytes()
    target = (
        os.environ["TEST_POSTGRES"]
        if engine == "postgres"
        else str(tmp_path / "new.db")
    )
    assert list(transfer(source, target).values()) == [1] * 4
    store = ReviewMetricsStore(target)
    assert store.get_summary()["total_tokens"] == 22
    assert store.feedback("rid", "fid")[0]["id"] == 5
    assert store.feedback("rid", "fid", {"category": "helpful"}) == [{"id": 6}]
    assert (
        store.record_review_run(
            dict(repository="org/demo", pull_number=7, status="completed")
        )
        == 8
    )
    with pytest.raises(ValueError, match="empty"):
        transfer(source, target)
    assert source.read_bytes() == before


def test_rollback(tmp_path):
    source = tmp_path / "old.db"
    legacy(source)
    with closing(sqlite3.connect(source)) as c:
        c.execute("UPDATE ai_runs SET run_id=99")
        c.commit()
    target = str(tmp_path / "new.db")
    with pytest.raises(ValueError, match="relationship"):
        transfer(source, target)
    assert ReviewMetricsStore(target).get_summary()["total_runs"] == 0
    with pytest.raises(ValueError, match="PostgreSQL"):
        _ = Settings(app_env="production", database_url="").storage


@pytest.mark.parametrize(
    "engine", ["sqlite"] + (["postgres"] if os.getenv("TEST_POSTGRES") else [])
)
def test_partial_storage(tmp_path, engine):
    from app.api.routes.operations import overview

    target = (
        os.environ["TEST_POSTGRES"]
        if engine == "postgres"
        else str(tmp_path / "partial.db")
    )
    store = ReviewMetricsStore(target)
    store.record_review_run(
        dict(
            repository="org/partial",
            pull_number=5,
            status="partial",
            reason="invalid_fields",
            review_id="fixture",
            ai={"failed_stage": "inline", "calls": 2},
            findings=[],
        )
    )
    (row,) = overview(store.database, "org/partial")["reviews"]
    assert (
        row["status"] == "partial"
        and row["usage"]["calls"] == 2
        and "incomplete" in row["warning"]
    )
