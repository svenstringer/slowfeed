"""Shared test fixtures."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
import pytest_asyncio

from curatedaily.config import AppConfig, FeedConfig, PreferencesConfig, ScoringConfig, WeightsConfig, DigestConfig
from curatedaily.db import get_db, init_db


@pytest.fixture
def sample_config() -> AppConfig:
    return AppConfig(
        feeds=[
            FeedConfig(url="https://example.com/feed.xml", name="Test Feed", category="tech"),
            FeedConfig(url="https://example.com/feed2.xml", name="Test Feed 2", category="world"),
        ],
        preferences=PreferencesConfig(
            topics_boost=["artificial intelligence", "software engineering"],
            topics_suppress=["celebrity gossip"],
            source_trust={"Test Feed": "high", "Test Feed 2": "medium"},
        ),
        scoring=ScoringConfig(
            weights=WeightsConfig(relevance=0.4, quality=0.4, source_trust=0.2),
        ),
        digest=DigestConfig(daily_limit=5),
    )


@pytest.fixture
def tmp_db_path(tmp_path) -> Path:
    return tmp_path / "test.db"


@pytest_asyncio.fixture
async def db(tmp_db_path):
    await init_db(tmp_db_path)
    async with get_db(tmp_db_path) as conn:
        yield conn


SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test Feed</title>
    <link>https://example.com</link>
    <description>A test feed</description>
    <item>
      <title>AI Advances in Software Engineering</title>
      <link>https://example.com/article1</link>
      <description>Researchers have made significant advances in AI-assisted software engineering tools.</description>
      <author>Jane Doe</author>
      <pubDate>Mon, 10 Feb 2026 08:00:00 GMT</pubDate>
    </item>
    <item>
      <title>Climate Policy Update</title>
      <link>https://example.com/article2</link>
      <description>New climate policy framework announced at international summit.</description>
      <author>John Smith</author>
      <pubDate>Mon, 10 Feb 2026 09:00:00 GMT</pubDate>
    </item>
    <item>
      <title>YOU WON'T BELIEVE THIS SHOCKING CELEBRITY GOSSIP!!!</title>
      <link>https://example.com/article3</link>
      <description>Short.</description>
      <pubDate>Mon, 10 Feb 2026 10:00:00 GMT</pubDate>
    </item>
  </channel>
</rss>"""


SAMPLE_ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Atom Test Feed</title>
  <link href="https://atomfeed.example.com"/>
  <entry>
    <title>Atom Article About AI</title>
    <link href="https://atomfeed.example.com/entry1"/>
    <summary>A deep dive into artificial intelligence research.</summary>
    <author><name>Alice</name></author>
    <updated>2026-02-10T07:00:00Z</updated>
  </entry>
</feed>"""
