"""API route definitions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from curatedaily.config import AppConfig
from curatedaily.db import get_db
from curatedaily.digest import generate_digest
from curatedaily.ingester import ingest_all_feeds
from curatedaily.models import (
    Article,
    DigestResponse,
    FeedInfo,
    HealthResponse,
)
from curatedaily.scoring.pipeline import ScoringPipeline
from curatedaily.scoring.quality import QualityScorer
from curatedaily.scoring.relevance import RelevanceScorer

router = APIRouter()
templates = Templates = None  # Set during app startup


def create_router(config: AppConfig, templates_dir: str) -> APIRouter:
    """Create and configure the API router."""
    tmpl = Jinja2Templates(directory=templates_dir)

    api = APIRouter()

    @api.get("/health", response_model=HealthResponse)
    async def health():
        return HealthResponse(status="ok")

    @api.get("/digest", response_model=DigestResponse)
    async def get_digest(date: Optional[str] = Query(None)):
        target_date = date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        async with get_db() as db:
            return await generate_digest(target_date, db, config)

    @api.get("/feeds", response_model=list[FeedInfo])
    async def list_feeds():
        async with get_db() as db:
            cursor = await db.execute("SELECT id, url, name, category, enabled FROM feeds")
            rows = await cursor.fetchall()
            return [FeedInfo(**dict(row)) for row in rows]

    @api.post("/feeds/refresh")
    async def refresh_feeds():
        count = await ingest_all_feeds(config)

        # Score new articles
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
            scored = 0
            for row in rows:
                article = Article(**dict(row))
                await pipeline.score_article(article, db)
                scored += 1

        return {"status": "ok", "articles_ingested": count, "articles_scored": scored}

    @api.get("/", response_class=HTMLResponse)
    async def digest_page(request: Request, date: Optional[str] = Query(None)):
        target_date = date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        async with get_db() as db:
            digest = await generate_digest(target_date, db, config)
        return tmpl.TemplateResponse(
            "digest.html",
            {"request": request, "digest": digest},
        )

    return api
