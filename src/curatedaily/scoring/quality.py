"""Heuristic quality scorer."""

from __future__ import annotations

import re

from curatedaily.models import Article, ScorerResult

DEFAULT_CLICKBAIT_WORDS = [
    "shocking",
    "you won't believe",
    "mind-blowing",
    "jaw-dropping",
    "insane",
    "destroys",
    "slams",
    "epic",
]


class QualityScorer:
    """Score articles using heuristic quality signals."""

    name: str = "quality"

    def __init__(self, clickbait_words: list[str] | None = None):
        self.clickbait_words = [w.lower() for w in (clickbait_words or DEFAULT_CLICKBAIT_WORDS)]

    async def score(self, article: Article) -> ScorerResult:
        score = 1.0
        penalties: list[str] = []
        title = article.title

        # ALL CAPS title
        if title == title.upper() and len(title) > 5:
            score -= 0.3
            penalties.append("ALL CAPS title")

        # Ends with ?! or !!!
        if re.search(r"\?!|!{3,}", title):
            score -= 0.2
            penalties.append("sensational punctuation")

        # Clickbait words in title
        title_lower = title.lower()
        for word in self.clickbait_words:
            if word in title_lower:
                score -= 0.2
                penalties.append(f"clickbait word: {word}")
                break  # Only penalize once for clickbait

        # Short summary
        if len(article.summary) < 50:
            score -= 0.1
            penalties.append("short summary")

        # No author
        if not article.author:
            score -= 0.05
            penalties.append("no author")

        score = max(0.0, min(1.0, score))
        reasoning = "; ".join(penalties) if penalties else "no quality issues"

        return ScorerResult(score=score, reasoning=reasoning)
