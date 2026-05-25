import asyncio
from contextlib import asynccontextmanager, suppress

import redis.asyncio as redis
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from warden import __version__
from warden.api.deps import callback_replay_worker, expiry_worker
from warden.api.routes import router
from warden.api.memory_routes import router as memory_router
from warden.api.orchestrator_routes import router as orchestrator_router
from warden.api.research_routes import router as research_router
from warden.api.schemas import HealthResponse
from warden.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = redis.from_url(settings.redis_url, decode_responses=True)
    workers = [
        asyncio.create_task(expiry_worker(app)),
        asyncio.create_task(callback_replay_worker(app)),
    ]
    yield
    for w in workers:
        w.cancel()
    for w in workers:
        with suppress(asyncio.CancelledError):
            await w
    await app.state.redis.aclose()


app = FastAPI(
    title="Warden",
    description="Oversight & accountability control plane for AI agents",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(memory_router)
app.include_router(orchestrator_router)
app.include_router(research_router)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__)


@app.get("/ready")
async def ready():
    """Readiness probe — checks Postgres and Redis connectivity."""
    checks = {"postgres": False, "redis": False}

    try:
        from sqlalchemy import text

        from warden.db.session import engine

        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["postgres"] = True
    except Exception:
        pass

    try:
        await app.state.redis.ping()
        checks["redis"] = True
    except Exception:
        pass

    all_ok = all(checks.values())
    return {"status": "ready" if all_ok else "degraded", "checks": checks}
