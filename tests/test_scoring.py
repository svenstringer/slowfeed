"""Tests for the scoring pipeline."""

from __future__ import annotations

import pytest

from curatedaily.db import init_db, get_db
from curatedaily.models import Article, ScorerResult
from curatedaily.scoring.pipeline import ScoringPipeline
from curatedaily.scoring.relevance import RelevanceScorer
from curatedaily.scoring.quality import QualityScorer


def _make_article(**kwargs) -> Article:
    defaults = {
        "id": 1,
        "feed_id": 1,
        "url": "https://example.com/test",
        "title": "Test Article",
        "summary": "A decent summary that is more than fifty characters long for testing purposes.",
        "content": "",
        "author": "Author",
        "published_at": "2026-02-10T08:00:00Z",
        "fetched_at": "2026-02-10T08:00:00Z",
        "dedup_hash": "abc123",
    }
    defaults.update(kwargs)
    return Article(**defaults)


# --- Relevance Scorer ---

@pytest.mark.asyncio
async def test_relevance_boost():
    scorer = RelevanceScorer(
        topics_boost=["artificial intelligence"],
        topics_suppress=[],
    )
    article = _make_article(title="Advances in Artificial Intelligence")
    result = await scorer.score(article)
    assert result.score == pytest.approx(0.6)  # 0.5 + 0.1


@pytest.mark.asyncio
async def test_relevance_suppress():
    scorer = RelevanceScorer(
        topics_boost=[],
        topics_suppress=["celebrity gossip"],
    )
    article = _make_article(title="Celebrity Gossip Roundup")
    result = await scorer.score(article)
    assert result.score == pytest.approx(0.3)  # 0.5 - 0.2


@pytest.mark.asyncio
async def test_relevance_no_match():
    scorer = RelevanceScorer(
        topics_boost=["quantum computing"],
        topics_suppress=["sports"],
    )
    article = _make_article(title="Weather Forecast")
    result = await scorer.score(article)
    assert result.score == pytest.approx(0.5)


@pytest.mark.asyncio
async def test_relevance_clamps_to_bounds():
    scorer = RelevanceScorer(
        topics_boost=[],
        topics_suppress=["a", "b", "c", "d", "e"],
    )
    article = _make_article(title="a b c d e")
    result = await scorer.score(article)
    assert result.score == 0.0  # 0.5 - 5*0.2 = -0.5, clamped to 0


# --- Quality Scorer ---

@pytest.mark.asyncio
async def test_quality_clean_article():
    scorer = QualityScorer()
    article = _make_article(
        title="Well Written Article About Policy",
        summary="A thorough analysis of recent policy changes and their implications for the future.",
        author="Jane Doe",
    )
    result = await scorer.score(article)
    assert result.score == pytest.approx(1.0)


@pytest.mark.asyncio
async def test_quality_all_caps():
    scorer = QualityScorer()
    article = _make_article(title="THIS IS ALL CAPS TITLE")
    result = await scorer.score(article)
    assert result.score <= 0.7  # -0.3 for ALL CAPS


@pytest.mark.asyncio
async def test_quality_clickbait():
    scorer = QualityScorer()
    article = _make_article(title="This Shocking Discovery Changes Everything")
    result = await scorer.score(article)
    assert result.score <= 0.8  # -0.2 for clickbait


@pytest.mark.asyncio
async def test_quality_multiple_penalties():
    scorer = QualityScorer()
    article = _make_article(
        title="YOU WON'T BELIEVE THIS SHOCKING NEWS!!!",
        summary="Short",
        author="",
    )
    result = await scorer.score(article)
    # -0.3 (caps) -0.2 (!!!) -0.2 (clickbait) -0.1 (short summary) -0.05 (no author) = 0.15
    assert result.score == pytest.approx(0.15)


# --- Pipeline ---

class MockScorer:
    name = "mock"

    async def score(self, article: Article) -> ScorerResult:
        return ScorerResult(score=0.75, reasoning="mock score")


@pytest.mark.asyncio
async def test_pipeline_stores_scores(tmp_path):
    db_path = tmp_path / "test.db"
    await init_db(db_path)

    async with get_db(db_path) as db:
        # Insert a feed and article
        await db.execute(
            "INSERT INTO feeds (url, name, category) VALUES (?, ?, ?)",
            ("https://example.com/feed", "Test", "tech"),
        )
        await db.execute(
            """INSERT INTO articles (feed_id, url, title, summary, author, dedup_hash)
               VALUES (1, 'https://example.com/a1', 'Test', 'Summary that is long enough for testing.', 'Author', 'hash1')""",
        )
        await db.commit()

        article = _make_article(id=1)
        pipeline = ScoringPipeline([MockScorer()])
        results = await pipeline.score_article(article, db)

        assert "mock" in results
        assert results["mock"].score == 0.75

        # Verify stored in DB
        cursor = await db.execute(
            "SELECT scorer_name, score FROM scores WHERE article_id = 1"
        )
        rows = await cursor.fetchall()
        assert len(rows) == 1
        assert rows[0]["scorer_name"] == "mock"
        assert rows[0]["score"] == pytest.approx(0.75)
