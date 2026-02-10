"""Tests for feed ingestion."""

from __future__ import annotations

import pytest

from curatedaily.ingester import compute_dedup_hash, fetch_feed, ingest_all_feeds
from curatedaily.db import init_db, get_db
from curatedaily.config import AppConfig, FeedConfig
from tests.conftest import SAMPLE_RSS, SAMPLE_ATOM


def test_fetch_feed_rss():
    articles = fetch_feed("https://example.com/feed", raw_xml=SAMPLE_RSS)
    assert len(articles) == 3
    assert articles[0].title == "AI Advances in Software Engineering"
    assert articles[0].url == "https://example.com/article1"
    assert articles[0].author == "Jane Doe"
    assert articles[0].published_at != ""


def test_fetch_feed_atom():
    articles = fetch_feed("https://atomfeed.example.com", raw_xml=SAMPLE_ATOM)
    assert len(articles) == 1
    assert articles[0].title == "Atom Article About AI"
    assert articles[0].url == "https://atomfeed.example.com/entry1"


def test_fetch_feed_handles_missing_fields():
    xml = """<?xml version="1.0"?>
    <rss version="2.0"><channel><title>T</title>
    <item><title>No Link</title></item>
    <item><link>https://example.com/no-title</link></item>
    <item><title>Has Both</title><link>https://example.com/ok</link></item>
    </channel></rss>"""
    articles = fetch_feed("https://example.com", raw_xml=xml)
    assert len(articles) == 1
    assert articles[0].title == "Has Both"


def test_compute_dedup_hash():
    h1 = compute_dedup_hash("Some Title", "https://example.com/article")
    h2 = compute_dedup_hash("some title", "https://example.com/other")
    assert h1 == h2  # Same lowercase title + same domain

    h3 = compute_dedup_hash("Different Title", "https://example.com/article")
    assert h1 != h3


@pytest.mark.asyncio
async def test_ingest_skips_duplicates(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    await init_db(db_path)

    # Patch fetch_feed to return our sample data
    from curatedaily import ingester
    monkeypatch.setattr(
        ingester, "fetch_feed",
        lambda url: fetch_feed(url, raw_xml=SAMPLE_RSS),
    )

    config = AppConfig(
        feeds=[FeedConfig(url="https://example.com/feed.xml", name="Test", category="tech")]
    )

    count1 = await ingest_all_feeds(config, db_path=db_path)
    assert count1 == 3

    # Second ingestion should insert 0 new
    count2 = await ingest_all_feeds(config, db_path=db_path)
    assert count2 == 0

    # Verify total articles in DB
    async with get_db(db_path) as db:
        cursor = await db.execute("SELECT COUNT(*) as cnt FROM articles")
        row = await cursor.fetchone()
        assert row["cnt"] == 3
