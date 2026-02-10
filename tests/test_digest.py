"""Tests for daily digest generation."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from curatedaily.config import AppConfig, PreferencesConfig, ScoringConfig, WeightsConfig, DigestConfig
from curatedaily.db import init_db, get_db
from curatedaily.digest import generate_digest


@pytest.fixture
def digest_config() -> AppConfig:
    return AppConfig(
        preferences=PreferencesConfig(
            source_trust={"Test Feed": "high"},
        ),
        scoring=ScoringConfig(
            weights=WeightsConfig(relevance=0.4, quality=0.4, source_trust=0.2),
        ),
        digest=DigestConfig(daily_limit=2),
    )


async def _seed_articles(db, count=5):
    """Insert a feed and articles with scores."""
    await db.execute(
        "INSERT INTO feeds (url, name, category) VALUES (?, ?, ?)",
        ("https://example.com/feed", "Test Feed", "tech"),
    )
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for i in range(count):
        await db.execute(
            """INSERT INTO articles (feed_id, url, title, summary, fetched_at, dedup_hash)
               VALUES (1, ?, ?, ?, ?, ?)""",
            (
                f"https://example.com/article{i}",
                f"Article {i}",
                f"Summary for article {i} that is long enough.",
                now,
                f"hash{i}",
            ),
        )
        # Add scores — higher index = higher relevance score
        await db.execute(
            "INSERT INTO scores (article_id, scorer_name, score) VALUES (?, 'relevance', ?)",
            (i + 1, 0.1 * (i + 1)),
        )
        await db.execute(
            "INSERT INTO scores (article_id, scorer_name, score) VALUES (?, 'quality', ?)",
            (i + 1, 0.8),
        )
    await db.commit()


@pytest.mark.asyncio
async def test_digest_respects_limit(tmp_path, digest_config):
    db_path = tmp_path / "test.db"
    await init_db(db_path)

    async with get_db(db_path) as db:
        await _seed_articles(db, count=5)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        digest = await generate_digest(today, db, digest_config)

    assert len(digest.articles) == 2  # daily_limit = 2
    assert digest.limit == 2


@pytest.mark.asyncio
async def test_digest_correct_ranking(tmp_path, digest_config):
    db_path = tmp_path / "test.db"
    await init_db(db_path)

    async with get_db(db_path) as db:
        await _seed_articles(db, count=5)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        digest = await generate_digest(today, db, digest_config)

    # Articles with higher index have higher relevance scores
    assert digest.articles[0].rank == 1
    assert digest.articles[1].rank == 2
    assert digest.articles[0].final_score >= digest.articles[1].final_score


@pytest.mark.asyncio
async def test_digest_immutability(tmp_path, digest_config):
    db_path = tmp_path / "test.db"
    await init_db(db_path)

    async with get_db(db_path) as db:
        await _seed_articles(db, count=5)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        digest1 = await generate_digest(today, db, digest_config)
        digest2 = await generate_digest(today, db, digest_config)

    assert len(digest1.articles) == len(digest2.articles)
    assert digest1.articles[0].title == digest2.articles[0].title


@pytest.mark.asyncio
async def test_digest_empty_when_no_articles(tmp_path, digest_config):
    db_path = tmp_path / "test.db"
    await init_db(db_path)

    async with get_db(db_path) as db:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        digest = await generate_digest(today, db, digest_config)

    assert len(digest.articles) == 0
