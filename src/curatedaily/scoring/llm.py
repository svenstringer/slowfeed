"""LLM-based article scorer."""

from __future__ import annotations

import asyncio
import json
import logging
import os

from curatedaily.config import LLMConfig
from curatedaily.models import Article, ScorerResult

logger = logging.getLogger(__name__)

PROMPT_TEMPLATE = """You are a news quality evaluator. Rate this article on a scale of 0.0 to 1.0.

Criteria:
- Provides genuine insight or background (not just breaking news)
- Is well-sourced and substantive
- Avoids sensationalism and emotional manipulation
- Is relevant to these topics: {topics}

Title: {title}
Summary: {summary}

Respond in JSON:
{{"score": 0.0-1.0, "reasoning": "one sentence explanation"}}"""


class LLMScorer:
    """Score articles using an LLM (Claude or Ollama)."""

    name: str = "llm"

    def __init__(self, llm_config: LLMConfig, topics_boost: list[str]):
        self.config = llm_config
        self.topics = ", ".join(topics_boost) if topics_boost else "general news"
        self._last_call = 0.0

    async def score(self, article: Article) -> ScorerResult:
        # Rate limit: 1 request per second
        now = asyncio.get_event_loop().time()
        elapsed = now - self._last_call
        if elapsed < 1.0:
            await asyncio.sleep(1.0 - elapsed)
        self._last_call = asyncio.get_event_loop().time()

        prompt = PROMPT_TEMPLATE.format(
            topics=self.topics,
            title=article.title,
            summary=article.summary,
        )

        try:
            if self.config.provider == "claude":
                return await self._score_claude(prompt)
            else:
                return await self._score_ollama(prompt)
        except Exception:
            logger.exception("LLM scoring failed for article %d", article.id)
            return ScorerResult(score=0.5, reasoning="LLM scoring failed")

    async def _score_claude(self, prompt: str) -> ScorerResult:
        import anthropic

        client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))
        message = client.messages.create(
            model=self.config.model,
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}],
        )
        return self._parse_response(message.content[0].text)

    async def _score_ollama(self, prompt: str) -> ScorerResult:
        import httpx

        base_url = self.config.base_url or "http://localhost:11434"
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{base_url}/api/generate",
                json={"model": self.config.model, "prompt": prompt, "stream": False},
                timeout=30.0,
            )
            resp.raise_for_status()
            return self._parse_response(resp.json()["response"])

    def _parse_response(self, text: str) -> ScorerResult:
        try:
            # Try to extract JSON from the response
            start = text.index("{")
            end = text.rindex("}") + 1
            data = json.loads(text[start:end])
            score = float(data["score"])
            score = max(0.0, min(1.0, score))
            reasoning = data.get("reasoning", "")
            return ScorerResult(score=score, reasoning=reasoning)
        except (ValueError, KeyError, json.JSONDecodeError):
            logger.warning("Failed to parse LLM response: %s", text[:200])
            return ScorerResult(score=0.5, reasoning="Failed to parse LLM response")
