import os
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings

# Tests opt into features explicitly. Keep the disposable runner URLs separate.
Settings.model_config["env_file"] = None
for name in (*Settings.model_fields, "CODESAVER_NUMBERED_DIFF"):
    os.environ.pop(name.upper(), None)


def local_only(event: str, args: tuple) -> None:
    if (
        event == "socket.connect"
        and isinstance(args[1], tuple)
        and args[1][0] not in {"localhost", "127.0.0.1", "::1"}
    ):
        raise PermissionError("Regression tests allow loopback only")


sys.addaudithook(local_only)
# Cache an isolated configuration before the application imports its settings.
with (
    patch.dict(os.environ, {}, clear=True),
    patch.dict(Settings.model_config, env_file=None),
):
    get_settings.cache_clear()
    get_settings()
from app.main import app  # noqa: E402


def pytest_configure(config: pytest.Config) -> None:
    """Avoid reusing a Windows temp directory owned by a different test runner."""
    if os.name != "nt" or "PYTEST_DEBUG_TEMPROOT" in os.environ:
        return
    root = TemporaryDirectory(prefix="ai-review-pytest-")
    config.add_cleanup(root.cleanup)
    env = pytest.MonkeyPatch()
    env.setenv("PYTEST_DEBUG_TEMPROOT", root.name)
    config.add_cleanup(env.undo)


@pytest.fixture
def client(monkeypatch, tmp_path):
    settings = get_settings()
    monkeypatch.setattr(settings, "github_webhook_secret", "fixture-only")
    monkeypatch.setattr(settings, "review_metrics_db_path", str(tmp_path / "test.db"))
    monkeypatch.setattr(settings, "allowed_repositories", [])
    monkeypatch.setattr(settings, "publish_reviews", False)
    monkeypatch.setattr(settings, "ai_routes", [])
    monkeypatch.setattr(settings, "ai_manual_model", None)
    monkeypatch.setattr(settings, "ai_cache_entries", 0)
    monkeypatch.setattr(settings, "ai_cost_limit", None)
    monkeypatch.setattr(settings, "ai_latency_ms", None)
    with TestClient(app) as api:
        yield api


@pytest.fixture(autouse=True)
def isolated_runtime(monkeypatch, tmp_path):
    settings = get_settings()
    monkeypatch.setattr(
        settings, "review_metrics_db_path", str(tmp_path / "isolated.db")
    )
    monkeypatch.setattr(settings, "publish_reviews", False)
    monkeypatch.delenv("CODESAVER_NUMBERED_DIFF", raising=False)
