"""APScheduler setup for periodic feed ingestion and digest generation."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from curatedaily.config import AppConfig
from curatedaily.db import get_db
from curatedaily.digest import generate_digest
from curatedaily.ingester import ingest_all_feeds
from curatedaily.scoring.pipeline import ScoringPipeline
from curatedaily.scoring.quality import QualityScorer
from curatedaily.scoring.relevance import RelevanceScorer
from curatedaily.models import Article

logger = logging.getLogger(__name__)


async def run_ingestion_and_scoring(config: AppConfig) -> None:
    """Fetch feeds, ingest articles, and score them."""
    logger.info("Starting scheduled ingestion and scoring")
    try:
        count = await ingest_all_feeds(config)
        logger.info("Ingested %d new articles", count)

        # Score unscored articles
        scorers = [
            RelevanceScorer(config.preferences.topics_boost, config.preferences.topics_suppress),
            QualityScorer(),
        ]
        pipeline = ScoringPipeline(scorers)

        async with get_db() as db:
            cursor = await db.execute(
                """SELECT a.id, a.feed_id, a.url, a.title, a.summary, a.content,
                          a.author, a.published_at, a.fetched_at, a.dedup_hash
                   FROM articles a
                   WHERE a.id NOT IN (SELECT DISTINCT article_id FROM scores)"""
            )
            rows = await cursor.fetchall()
            for row in rows:
                article = Article(**dict(row))
                await pipeline.score_article(article, db)

        logger.info("Scored %d articles", len(rows))
    except Exception:
        logger.exception("Ingestion/scoring failed")


async def run_digest_generation(config: AppConfig) -> None:
    """Generate today's digest."""
    logger.info("Starting scheduled digest generation")
    try:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        async with get_db() as db:
            digest = await generate_digest(today, db, config)
            logger.info("Generated digest for %s with %d articles", today, len(digest.articles))
    except Exception:
        logger.exception("Digest generation failed")


def setup_scheduler(config: AppConfig) -> AsyncIOScheduler:
    """Create and configure the APScheduler instance."""
    scheduler = AsyncIOScheduler()

    # Feed ingestion every 2 hours
    scheduler.add_job(
        run_ingestion_and_scoring,
        "interval",
        hours=2,
        args=[config],
        id="ingest_and_score",
        name="Feed ingestion and scoring",
    )

    # Daily digest generation
    hour, minute = config.digest.generation_time.split(":")
    scheduler.add_job(
        run_digest_generation,
        "cron",
        hour=int(hour),
        minute=int(minute),
        args=[config],
        id="daily_digest",
        name="Daily digest generation",
    )

    return scheduler
