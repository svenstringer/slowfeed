"""Scoring pipeline orchestrator."""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable

from curatedaily.models import Article, ScorerResult

logger = logging.getLogger(__name__)


@runtime_checkable
class Scorer(Protocol):
    """Protocol for article scorers."""

    name: str

    async def score(self, article: Article) -> ScorerResult: ...


class ScoringPipeline:
    """Orchestrates running multiple scorers on articles and storing results."""

    def __init__(self, scorers: list[Scorer]):
        self.scorers = scorers

    async def score_article(self, article: Article, db) -> dict[str, ScorerResult]:
        """Run all scorers on an article and store results.

        Returns:
            Dict mapping scorer name to result.
        """
        results: dict[str, ScorerResult] = {}
        for scorer in self.scorers:
            try:
                result = await scorer.score(article)
                result = ScorerResult(
                    score=max(0.0, min(1.0, result.score)),
                    reasoning=result.reasoning,
                )
                results[scorer.name] = result

                await db.execute(
                    """INSERT INTO scores (article_id, scorer_name, score, reasoning)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(article_id, scorer_name) DO UPDATE
                       SET score=excluded.score, reasoning=excluded.reasoning,
                           scored_at=strftime('%Y-%m-%dT%H:%M:%SZ', 'now')""",
                    (article.id, scorer.name, result.score, result.reasoning),
                )
            except Exception:
                logger.exception("Scorer %s failed on article %d", scorer.name, article.id)
                results[scorer.name] = ScorerResult(score=0.5, reasoning="scorer error")

        await db.commit()
        return results
