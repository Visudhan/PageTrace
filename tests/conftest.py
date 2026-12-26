"""Shared pytest fixtures with isolated local storage per test."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(autouse=True)
def clear_dependency_overrides():
    """Prevent FastAPI provider overrides from leaking between tests."""
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """Point the app at a temporary data folder so tests never touch real data."""
    isolated_dir = tmp_path / "data"
    monkeypatch.setenv("RAG_DATA_DIR", str(isolated_dir))
    monkeypatch.delenv("RAG_CHROMA_DIR", raising=False)
    monkeypatch.delenv("RAG_INDEX_STATE_PATH", raising=False)
    return isolated_dir


@pytest.fixture
def client(data_dir):
    with TestClient(app) as test_client:
        yield test_client
