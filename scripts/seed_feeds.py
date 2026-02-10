#!/usr/bin/env python3
"""Helper to populate initial feeds from config.yaml into the database."""

import asyncio
from pathlib import Path

from curatedaily.config import load_config
from curatedaily.db import get_db, init_db


async def main():
    config = load_config(Path("config.yaml"))
    await init_db()

    async with get_db() as db:
        for feed in config.feeds:
            await db.execute(
                """INSERT INTO feeds (url, name, category) VALUES (?, ?, ?)
                   ON CONFLICT(url) DO UPDATE SET name=excluded.name, category=excluded.category""",
                (feed.url, feed.name, feed.category),
            )
        await db.commit()

    async with get_db() as db:
        cursor = await db.execute("SELECT id, name, url, category FROM feeds")
        rows = await cursor.fetchall()
        print(f"Seeded {len(rows)} feeds:")
        for row in rows:
            print(f"  [{row['id']}] {row['name']} ({row['category']}) - {row['url']}")


if __name__ == "__main__":
    asyncio.run(main())
