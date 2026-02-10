"""Keyword relevance scorer."""

from __future__ import annotations

from curatedaily.models import Article, ScorerResult


class RelevanceScorer:
    """Score articles based on keyword matching against boost/suppress topics."""

    name: str = "relevance"

    def __init__(self, topics_boost: list[str], topics_suppress: list[str]):
        self.topics_boost = [t.lower() for t in topics_boost]
        self.topics_suppress = [t.lower() for t in topics_suppress]

    async def score(self, article: Article) -> ScorerResult:
        text = (article.title + " " + article.summary).lower()

        boost_matches = sum(1 for t in self.topics_boost if t in text)
        suppress_matches = sum(1 for t in self.topics_suppress if t in text)

        score = 0.5 + boost_matches * 0.1 - suppress_matches * 0.2
        score = max(0.0, min(1.0, score))

        parts = []
        if boost_matches:
            parts.append(f"{boost_matches} boost match(es)")
        if suppress_matches:
            parts.append(f"{suppress_matches} suppress match(es)")
        reasoning = "; ".join(parts) if parts else "no topic matches"

        return ScorerResult(score=score, reasoning=reasoning)
