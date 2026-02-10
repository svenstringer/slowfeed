"""Tests for database setup and queries."""

from __future__ import annotations

import pytest

from curatedaily.db import get_db, init_db


@pytest.mark.asyncio
async def test_tables_created(tmp_path):
    db_path = tmp_path / "test.db"
    await init_db(db_path)

    async with get_db(db_path) as db:
        cursor = await db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [row["name"] for row in await cursor.fetchall()]

    assert "feeds" in tables
    assert "articles" in tables
    assert "scores" in tables
    assert "digest_entries" in tables


@pytest.mark.asyncio
async def test_insert_and_select_feed(tmp_path):
    db_path = tmp_path / "test.db"
    await init_db(db_path)

    async with get_db(db_path) as db:
        await db.execute(
            "INSERT INTO feeds (url, name, category) VALUES (?, ?, ?)",
            ("https://example.com/feed", "Test", "tech"),
        )
        await db.commit()

        cursor = await db.execute("SELECT * FROM feeds WHERE url = ?", ("https://example.com/feed",))
        row = await cursor.fetchone()

    assert row is not None
    assert row["name"] == "Test"
    assert row["category"] == "tech"
    assert row["enabled"] == 1


@pytest.mark.asyncio
async def test_article_dedup_hash_index(tmp_path):
    db_path = tmp_path / "test.db"
    await init_db(db_path)

    async with get_db(db_path) as db:
        cursor = await db.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_articles_dedup_hash'"
        )
        row = await cursor.fetchone()

    assert row is not None
