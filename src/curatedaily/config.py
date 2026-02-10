"""Load and validate config.yaml using Pydantic models."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field


class FeedConfig(BaseModel):
    url: str
    name: str
    category: str = ""


class PreferencesConfig(BaseModel):
    topics_boost: list[str] = []
    topics_suppress: list[str] = []
    source_trust: dict[str, str] = {}


class WeightsConfig(BaseModel):
    relevance: float = 0.4
    quality: float = 0.4
    source_trust: float = 0.2


class ScoringConfig(BaseModel):
    weights: WeightsConfig = Field(default_factory=WeightsConfig)
    use_llm: bool = False


class LLMConfig(BaseModel):
    provider: str = "claude"
    model: str = "claude-sonnet-4-20250514"
    base_url: Optional[str] = None


class DigestConfig(BaseModel):
    daily_limit: int = 15
    generation_time: str = "06:00"


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000


class AppConfig(BaseModel):
    feeds: list[FeedConfig] = []
    preferences: PreferencesConfig = Field(default_factory=PreferencesConfig)
    scoring: ScoringConfig = Field(default_factory=ScoringConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    digest: DigestConfig = Field(default_factory=DigestConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)


def load_config(path: str | Path | None = None) -> AppConfig:
    """Load and validate configuration from a YAML file.

    Args:
        path: Path to config.yaml. Defaults to config.yaml in the project root.

    Returns:
        Validated AppConfig instance.

    Raises:
        FileNotFoundError: If config file doesn't exist.
        pydantic.ValidationError: If config is invalid.
    """
    if path is None:
        path = Path("config.yaml")
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path) as f:
        raw = yaml.safe_load(f)

    if raw is None:
        raw = {}

    return AppConfig(**raw)
