# Curatedaily

A self-hosted news curation service that crawls RSS/Atom feeds, scores articles for relevance and quality, and serves a fixed daily digest with a hard cap on items to prevent doomscrolling.

## Quickstart

1. Clone and configure:

```bash
git clone <repo-url> && cd curatedaily
cp config.yaml config.yaml  # Edit with your feeds and preferences
```

2. Run with Docker:

```bash
docker compose up --build
```

3. Open `http://localhost:8000` to view your digest.

## Configuration

All configuration lives in `config.yaml`. See the inline comments for available options:

- **feeds** — RSS/Atom feed URLs to crawl
- **preferences** — Topics to boost/suppress, source trust tiers
- **scoring** — Weights for composite scoring, LLM toggle
- **digest** — Daily article limit and generation time
- **server** — Host and port

## API

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Server-rendered digest page |
| `/health` | GET | Health check |
| `/digest` | GET | Today's digest as JSON (`?date=YYYY-MM-DD` for past) |
| `/feeds` | GET | List configured feeds |
| `/feeds/refresh` | POST | Trigger immediate ingestion + scoring |
| `/docs` | GET | OpenAPI documentation |

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
