# Deploy

Local and self-hosted deployment via Docker Compose.

## Quick start

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec core alembic upgrade head   # or: make migrate
```

| Service | Container | Host port | Required |
|---------|-----------|-----------|----------|
| `postgres` | postgres:16 | 5432 | Yes |
| `redis` | redis:7 | 6379 | Yes |
| `core` | FastAPI + Alembic | 8001 | Yes |
| `web` | Next.js | 3001 | Yes |
| `worker` | Queue + scheduler | — | Yes (orchestrator) |
| `gateway` | MCP gateway | — | Optional (`--profile gateway`) |
| `proxy` | OpenAI proxy | 9000 | Optional (`--profile proxy`) |

## Services

### Core API (`core`)

- Runs Alembic migrations on startup
- Uvicorn with hot reload in development
- Env: `DATABASE_URL`, `REDIS_URL`, `WARDEN_SECRET_KEY`, `WARDEN_CORS_ORIGINS`

### Worker (`worker`)

- Consumes Redis Stream `warden:runs:queue`
- Runs cron scheduler tick (schedules, delayed runs, TTL expiry)
- Must be running for orchestrator task execution
- See [apps/worker/README.md](../apps/worker/README.md)

### Web (`web`)

- Build arg `NEXT_PUBLIC_API_URL` must point to the API as seen from the browser
- Default: `http://localhost:8001`

## Environment variables

Copy [.env.example](../.env.example). All services read from the root `.env`.

### Ports

| Variable | Default | Service |
|----------|---------|---------|
| `WEB_PORT` | 3001 | Dashboard |
| `CORE_PORT` | 8001 | API |
| `POSTGRES_PORT` | 5432 | Postgres |
| `REDIS_PORT` | 6379 | Redis |
| `PROXY_PORT` | 9000 | OpenAI proxy |

### Core

| Variable | Default | Purpose |
|----------|---------|---------|
| `DATABASE_URL` | local postgres | Async SQLAlchemy URL |
| `REDIS_URL` | redis://localhost:6379/0 | Queue, cache, pub/sub |
| `WARDEN_ENV` | development | Environment label |
| `WARDEN_SECRET_KEY` | dev-secret | Signing / HMAC |
| `WARDEN_CORS_ORIGINS` | http://localhost:3001 | Allowed browser origins |
| `WARDEN_API_PUBLIC_URL` | http://localhost:8001 | Public callback base URL |
| `SLACK_WEBHOOK_URL` | — | Approval Slack alerts |

### Worker

| Variable | Default | Purpose |
|----------|---------|---------|
| `WARDEN_WORKER_ID` | worker-1 | Redis consumer name |
| `WARDEN_WORKER_CONSUMER_GROUP` | warden-workers | Stream consumer group |
| `WARDEN_WORKER_POLL_BLOCK_MS` | 5000 | XREAD block timeout |
| `WARDEN_WORKER_BATCH_SIZE` | 10 | Messages per read |
| `WARDEN_SCHEDULER_INTERVAL_SECONDS` | 30 | Cron tick interval |

### Web

| Variable | Default | Purpose |
|----------|---------|---------|
| `NEXT_PUBLIC_API_URL` | http://localhost:8001 | Browser → API |

## Optional profiles

```bash
# MCP gateway (stdio MCP server for agents)
docker compose --profile gateway up -d

# OpenAI-compatible proxy (gates tool calls inline)
docker compose --profile proxy up -d
```

## Health checks

```bash
curl http://localhost:8001/health
curl http://localhost:8001/v1/dashboard/stats
```

## Production notes

- Change `WARDEN_SECRET_KEY` and Postgres credentials
- Set `WARDEN_ENV=production`; disable uvicorn `--reload`
- Run at least one worker replica; scale horizontally with distinct `WARDEN_WORKER_ID`
- Point `NEXT_PUBLIC_API_URL` at your public API hostname
- Cloud Run / Terraform / CI — **not yet scaffolded** (Phase 1+)

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Runs stuck in `queued` | Ensure `worker` service is running |
| Dashboard can't reach API | Check `NEXT_PUBLIC_API_URL` matches host-accessible API URL |
| Migrations fail | `docker compose exec core alembic upgrade head` |
| CORS errors | Add dashboard origin to `WARDEN_CORS_ORIGINS` |
