"""Pydantic models for internal use and API responses."""

from __future__ import annotations

from pydantic import BaseModel


class RawArticle(BaseModel):
    """An article as parsed from an RSS/Atom feed."""

    title: str
    url: str
    summary: str = ""
    author: str = ""
    published_at: str = ""


class Article(BaseModel):
    """An article stored in the database."""

    id: int
    feed_id: int
    url: str
    title: str
    summary: str = ""
    content: str = ""
    author: str = ""
    published_at: str = ""
    fetched_at: str = ""
    dedup_hash: str = ""


class ScorerResult(BaseModel):
    """Result from a single scorer."""

    score: float
    reasoning: str = ""


class ScoreEntry(BaseModel):
    """A score record from the database."""

    scorer_name: str
    score: float
    reasoning: str = ""


class DigestArticle(BaseModel):
    """An article as returned in a digest response."""

    rank: int
    title: str
    url: str
    summary: str = ""
    source: str = ""
    published_at: str = ""
    final_score: float = 0.0
    scores: dict[str, float] = {}


class DigestResponse(BaseModel):
    """Response for the GET /digest endpoint."""

    date: str
    limit: int
    articles: list[DigestArticle]


class FeedInfo(BaseModel):
    """Feed info for the GET /feeds endpoint."""

    id: int
    url: str
    name: str
    category: str
    enabled: bool


class HealthResponse(BaseModel):
    """Response for the GET /health endpoint."""

    status: str = "ok"
