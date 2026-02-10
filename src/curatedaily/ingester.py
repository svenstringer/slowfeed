"""Feed fetching, parsing, and ingestion pipeline."""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import feedparser
import httpx

from curatedaily.config import AppConfig
from curatedaily.db import get_db
from curatedaily.models import RawArticle

logger = logging.getLogger(__name__)


def _parse_date(entry: dict) -> str:
    """Extract and normalize a published date from a feed entry."""
    for key in ("published", "updated"):
        val = entry.get(key)
        if val:
            try:
                dt = parsedate_to_datetime(val)
                return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            except Exception:
                pass
    # feedparser also exposes *_parsed tuples
    for key in ("published_parsed", "updated_parsed"):
        tp = entry.get(key)
        if tp:
            try:
                dt = datetime(*tp[:6], tzinfo=timezone.utc)
                return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            except Exception:
                pass
    return ""


def fetch_feed(feed_url: str, raw_xml: str | None = None) -> list[RawArticle]:
    """Parse an RSS/Atom feed and return a list of RawArticles.

    Args:
        feed_url: The feed URL (used if raw_xml is not provided).
        raw_xml: Optional pre-fetched XML string (useful for testing).

    Returns:
        List of parsed RawArticle objects.
    """
    if raw_xml is not None:
        parsed = feedparser.parse(raw_xml)
    else:
        parsed = feedparser.parse(feed_url)

    articles: list[RawArticle] = []
    for entry in parsed.entries:
        title = entry.get("title", "").strip()
        link = entry.get("link", "").strip()
        if not title or not link:
            continue

        summary = entry.get("summary", "").strip()
        author = entry.get("author", "").strip()
        published_at = _parse_date(entry)

        articles.append(
            RawArticle(
                title=title,
                url=link,
                summary=summary,
                author=author,
                published_at=published_at,
            )
        )

    return articles


def compute_dedup_hash(title: str, url: str) -> str:
    """Compute deduplication hash from lowercase title + URL domain."""
    domain = urlparse(url).netloc
    raw = title.lower() + domain
    return hashlib.sha256(raw.encode()).hexdigest()


async def ingest_all_feeds(config: AppConfig, db_path=None) -> int:
    """Fetch all enabled feeds and insert new articles into the database.

    Returns:
        Number of new articles inserted.
    """
    inserted = 0
    async with get_db(db_path) as db:
        # Ensure feeds exist in the feeds table
        for feed_cfg in config.feeds:
            await db.execute(
                """INSERT INTO feeds (url, name, category) VALUES (?, ?, ?)
                   ON CONFLICT(url) DO UPDATE SET name=excluded.name, category=excluded.category""",
                (feed_cfg.url, feed_cfg.name, feed_cfg.category),
            )
        await db.commit()

        for feed_cfg in config.feeds:
            # Get feed_id
            cursor = await db.execute("SELECT id, enabled FROM feeds WHERE url = ?", (feed_cfg.url,))
            row = await cursor.fetchone()
            if not row or not row["enabled"]:
                continue
            feed_id = row["id"]

            try:
                articles = fetch_feed(feed_cfg.url)
            except Exception:
                logger.exception("Failed to fetch feed: %s", feed_cfg.url)
                continue

            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            for article in articles:
                dedup = compute_dedup_hash(article.title, article.url)

                # Check for duplicate
                cursor = await db.execute(
                    "SELECT 1 FROM articles WHERE dedup_hash = ?", (dedup,)
                )
                if await cursor.fetchone():
                    continue

                await db.execute(
                    """INSERT INTO articles (feed_id, url, title, summary, author, published_at, fetched_at, dedup_hash)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        feed_id,
                        article.url,
                        article.title,
                        article.summary,
                        article.author,
                        article.published_at,
                        now,
                        dedup,
                    ),
                )
                inserted += 1

        await db.commit()

    logger.info("Ingested %d new articles", inserted)
    return inserted
