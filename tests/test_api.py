"""Tests for API routes."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from curatedaily.api.routes import create_router
from curatedaily.config import AppConfig, FeedConfig, PreferencesConfig, DigestConfig, ScoringConfig, WeightsConfig
from curatedaily.db import init_db, get_db, DB_PATH


@pytest.fixture
def test_config(tmp_path) -> AppConfig:
    return AppConfig(
        feeds=[FeedConfig(url="https://example.com/feed", name="Test", category="tech")],
        preferences=PreferencesConfig(source_trust={"Test": "high"}),
        scoring=ScoringConfig(weights=WeightsConfig()),
        digest=DigestConfig(daily_limit=10),
    )


@pytest.fixture
def client(tmp_path, test_config):
    db_path = tmp_path / "test.db"
    templates_dir = str(Path(__file__).parent.parent / "templates")

    import curatedaily.db as db_mod
    import curatedaily.api.routes as routes_mod

    # Patch DB_PATH for tests
    original_db_path = db_mod.DB_PATH
    db_mod.DB_PATH = db_path

    import asyncio
    asyncio.get_event_loop().run_until_complete(init_db(db_path))

    app = FastAPI()
    app.include_router(create_router(test_config, templates_dir))

    with TestClient(app) as tc:
        yield tc

    db_mod.DB_PATH = original_db_path


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_get_digest_empty(client):
    resp = client.get("/digest")
    assert resp.status_code == 200
    data = resp.json()
    assert data["articles"] == []
    assert "date" in data


def test_get_feeds_empty(client):
    resp = client.get("/feeds")
    assert resp.status_code == 200
    assert resp.json() == []


def test_digest_page_renders(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Curatedaily" in resp.text
    assert "No articles" in resp.text
