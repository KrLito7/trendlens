"""Shared pytest fixtures for isolated FastAPI + SQLite testing."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    db_file = tmp_path / "trendlens_test.db"
    monkeypatch.setenv("TRENDLENS_DB_PATH", str(db_file))
    monkeypatch.setenv("TRENDLENS_SECRET_KEY", "pytest-deterministic-secret-key-0123456789")
    monkeypatch.setenv("TRENDLENS_DEMO_MODE", "true")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("TRENDLENS_LLM_API_KEY", raising=False)

    get_settings.cache_clear()
    application = create_app()
    with TestClient(application) as test_client:
        yield test_client
    get_settings.cache_clear()
