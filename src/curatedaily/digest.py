"""Daily budget selection logic."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from curatedaily.config import AppConfig
from curatedaily.models import DigestArticle, DigestResponse

logger = logging.getLogger(__name__)

TRUST_MAP = {"high": 1.0, "medium": 0.6, "low": 0.3}


async def generate_digest(date: str, db, config: AppConfig) -> DigestResponse:
    """Generate or retrieve a daily digest.

    If a digest already exists for the given date, return it (immutable).
    Otherwise, rank articles from the last 24h and select top N.

    Args:
        date: Date string in YYYY-MM-DD format.
        db: Database connection.
        config: Application config.

    Returns:
        DigestResponse with ranked articles.
    """
    limit = config.digest.daily_limit

    # Check if digest already exists for this date
    cursor = await db.execute(
        """SELECT de.rank, de.final_score, a.title, a.url, a.summary, a.published_at,
                  f.name as source, a.id as article_id
           FROM digest_entries de
           JOIN articles a ON de.article_id = a.id
           JOIN feeds f ON a.feed_id = f.id
           WHERE de.digest_date = ?
           ORDER BY de.rank""",
        (date,),
    )
    existing = await cursor.fetchall()

    if existing:
        articles = []
        for row in existing:
            scores = await _get_scores(db, row["article_id"])
            articles.append(
                DigestArticle(
                    rank=row["rank"],
                    title=row["title"],
                    url=row["url"],
                    summary=row["summary"],
                    source=row["source"],
                    published_at=row["published_at"],
                    final_score=row["final_score"],
                    scores=scores,
                )
            )
        return DigestResponse(date=date, limit=limit, articles=articles)

    # Generate new digest: get articles from last 24h window around the date
    date_dt = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    window_start = (date_dt - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    window_end = (date_dt + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Build source trust lookup
    source_trust = {}
    for name, tier in config.preferences.source_trust.items():
        source_trust[name] = TRUST_MAP.get(tier, 0.5)

    weights = config.scoring.weights

    # Get articles with their scores
    cursor = await db.execute(
        """SELECT a.id, a.title, a.url, a.summary, a.published_at, f.name as source
           FROM articles a
           JOIN feeds f ON a.feed_id = f.id
           WHERE a.fetched_at >= ? AND a.fetched_at <= ?""",
        (window_start, window_end),
    )
    candidates = await cursor.fetchall()

    scored_articles = []
    for row in candidates:
        scores = await _get_scores(db, row["id"])
        trust_score = source_trust.get(row["source"], 0.5)
        final_score = (
            scores.get("relevance", 0.5) * weights.relevance
            + scores.get("quality", 0.5) * weights.quality
            + trust_score * weights.source_trust
        )
        scores["source_trust"] = trust_score
        scored_articles.append(
            {
                "article_id": row["id"],
                "title": row["title"],
                "url": row["url"],
                "summary": row["summary"],
                "source": row["source"],
                "published_at": row["published_at"],
                "final_score": round(final_score, 4),
                "scores": scores,
            }
        )

    # Sort by final_score descending and take top N
    scored_articles.sort(key=lambda x: x["final_score"], reverse=True)
    top = scored_articles[:limit]

    # Store in digest_entries
    articles = []
    for rank, item in enumerate(top, 1):
        await db.execute(
            """INSERT INTO digest_entries (article_id, digest_date, rank, final_score)
               VALUES (?, ?, ?, ?)""",
            (item["article_id"], date, rank, item["final_score"]),
        )
        articles.append(
            DigestArticle(
                rank=rank,
                title=item["title"],
                url=item["url"],
                summary=item["summary"],
                source=item["source"],
                published_at=item["published_at"],
                final_score=item["final_score"],
                scores=item["scores"],
            )
        )
    await db.commit()

    logger.info("Generated digest for %s with %d articles", date, len(articles))
    return DigestResponse(date=date, limit=limit, articles=articles)


async def _get_scores(db, article_id: int) -> dict[str, float]:
    """Get all scores for an article as a dict."""
    cursor = await db.execute(
        "SELECT scorer_name, score FROM scores WHERE article_id = ?",
        (article_id,),
    )
    rows = await cursor.fetchall()
    return {row["scorer_name"]: row["score"] for row in rows}
