"""Tests for configuration loading."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from pydantic import ValidationError

from curatedaily.config import load_config


def test_load_valid_config(tmp_path):
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text("""
feeds:
  - url: "https://example.com/feed.xml"
    name: "Test"
    category: "tech"
preferences:
  topics_boost:
    - "AI"
  topics_suppress:
    - "sports"
  source_trust:
    "Test": "high"
scoring:
  weights:
    relevance: 0.4
    quality: 0.4
    source_trust: 0.2
  use_llm: false
digest:
  daily_limit: 10
  generation_time: "07:00"
server:
  host: "0.0.0.0"
  port: 8000
""")
    config = load_config(cfg_path)
    assert len(config.feeds) == 1
    assert config.feeds[0].name == "Test"
    assert config.preferences.topics_boost == ["AI"]
    assert config.scoring.weights.relevance == 0.4
    assert config.digest.daily_limit == 10


def test_load_config_with_defaults(tmp_path):
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text("feeds: []\n")
    config = load_config(cfg_path)
    assert config.feeds == []
    assert config.digest.daily_limit == 15
    assert config.scoring.use_llm is False


def test_load_config_missing_file():
    with pytest.raises(FileNotFoundError):
        load_config("/nonexistent/config.yaml")


def test_load_config_empty_file(tmp_path):
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text("")
    config = load_config(cfg_path)
    assert config.feeds == []
