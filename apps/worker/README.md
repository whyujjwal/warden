# Warden Worker

Standalone process that executes orchestrator task runs and drives the cron scheduler.

## What it does

1. **Queue worker** — reads from Redis Stream `warden:runs:queue`, executes runs via `RunExecutor`, handles retries and concurrency limits
2. **Scheduler** — every N seconds: fires due cron schedules, promotes delayed runs, expires TTL runs, times out long-running runs and stale wait tokens, marks crashed runs

## Run locally

**With Docker (recommended):**

```bash
make up    # worker service starts automatically
```

**Outside Docker:**

```bash
make worker
# equivalent to:
# cd apps/core && pip install -e .
# cd apps/worker && pip install -e .
# PYTHONPATH=apps/core python -m warden_worker.main
```

Requires Postgres and Redis (from `make up` or local install).

## Configuration

Env prefix `WARDEN_` (see [deploy/README.md](../../deploy/README.md)):

| Variable | Default | Purpose |
|----------|---------|---------|
| `WORKER_ID` | `worker-1` | Consumer name in Redis |
| `WORKER_CONSUMER_GROUP` | `warden-workers` | Stream consumer group |
| `WORKER_POLL_BLOCK_MS` | `5000` | Block timeout on XREAD |
| `WORKER_BATCH_SIZE` | `10` | Max messages per read |
| `SCHEDULER_INTERVAL_SECONDS` | `30` | Scheduler tick interval |

Also requires `DATABASE_URL` and `REDIS_URL`.

## Architecture

```
API trigger ──► Redis Stream (warden:runs:queue)
                      │
                      ▼
              warden_worker.main
                 ├── run_queue_worker()
                 └── scheduler_worker()
                      │
                      ▼
              OrchestratorService.execute_run()
                      │
                      ▼
              Policy gate per step → approvals → audit
```

Events publish to `warden:runs:events` for dashboard SSE.

## Scaling

Run multiple worker processes with distinct `WARDEN_WORKER_ID` values. They share the same consumer group; Redis assigns messages across consumers.

## Verify

```bash
make demo-orchestrator
# or watch http://localhost:3001/runs
```
