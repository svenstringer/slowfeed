"""FastAPI application entry point."""

from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from curatedaily.api.routes import create_router
from curatedaily.config import load_config
from curatedaily.db import init_db
from curatedaily.scheduler import setup_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def find_config_path() -> Path:
    """Search for config.yaml in common locations."""
    candidates = [
        Path("config.yaml"),
        Path("/app/config.yaml"),
        Path(__file__).parent.parent.parent.parent / "config.yaml",
    ]
    for p in candidates:
        if p.exists():
            logger.info("Found config at %s", p.resolve())
            return p
    raise FileNotFoundError(
        f"config.yaml not found; searched {[str(c.resolve()) for c in candidates]}"
    )


def find_templates_dir() -> str:
    """Locate the templates directory."""
    candidates = [
        Path("templates"),
        Path("/app/templates"),
        Path(__file__).parent.parent.parent.parent / "templates",
    ]
    for p in candidates:
        if p.is_dir():
            logger.info("Found templates at %s", p.resolve())
            return str(p)
    raise FileNotFoundError(
        f"templates directory not found; searched {[str(c.resolve()) for c in candidates]}"
    )


try:
    config = load_config(find_config_path())
except Exception:
    logger.exception("Failed to load configuration")
    sys.exit(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialize DB and start scheduler."""
    await init_db()
    scheduler = setup_scheduler(config)
    scheduler.start()
    logger.info("Scheduler started")
    yield
    scheduler.shutdown()
    logger.info("Scheduler stopped")


app = FastAPI(title="Curatedaily", version="0.1.0", lifespan=lifespan)
app.include_router(create_router(config, find_templates_dir()))
