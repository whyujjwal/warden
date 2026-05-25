#!/usr/bin/env python3
"""
Demo: trigger payment-flow task and watch run progress through the orchestrator worker.

Prerequisites:
  make up          # postgres + redis + core
  make migrate     # includes orchestrator tables (005)
  make worker      # run queue consumer + scheduler (separate terminal)

Usage:
  python scripts/demo_orchestrator_flow.py
"""

from __future__ import annotations

import asyncio
import sys
import time
from uuid import UUID

import redis.asyncio as aioredis

from sqlalchemy.orm import selectinload

from warden.approvals.service import ApprovalService
from warden.config import settings
from warden.db.models import TaskRun
from warden.db.session import async_session_factory
from warden.orchestrator.queue import RunQueue
from warden.orchestrator.service import OrchestratorService
from warden.orchestrator.status import RunStatus

AGENT_ID = UUID("550e8400-e29b-41d4-a716-446655440000")
TASK_ID = "payment-flow"
POLL_INTERVAL = 1.0
MAX_WAIT_SECONDS = 120


def _fmt_run(run) -> str:
    steps = getattr(run, "steps", None) or []
    step_bits = ", ".join(f"{s.step_name}={s.status}" for s in steps) if steps else "—"
    return f"status={run.status} attempt={run.attempt}/{run.max_attempts} steps=[{step_bits}]"


async def _auto_approve_pending(session, redis, run) -> bool:
    """Approve any step waiting on human approval (demo convenience)."""
    if run.status != RunStatus.WAITING_APPROVAL.value:
        return False

    checkpoint = run.checkpoint or {}
    approval_id = checkpoint.get("approval_id")
    if not approval_id:
        return False

    approvals = ApprovalService(session, redis)
    await approvals.decide(UUID(approval_id), approved=True, decided_by=None)

    orch = OrchestratorService(session, RunQueue(redis))
    await orch.resume_after_approval(run.id, approved=True, output={"approved_by": "demo"})
    await session.commit()
    print(f"  ✓ Auto-approved {approval_id} and resumed run")
    return True


async def main() -> None:
    redis = aioredis.from_url(settings.redis_url, decode_responses=True)

    try:
        await redis.ping()
    except Exception as exc:
        print(f"Cannot connect to Redis at {settings.redis_url}: {exc}")
        print("Start infrastructure: make up")
        sys.exit(1)

    queue = RunQueue(redis)
    started = time.monotonic()

    async with async_session_factory() as session:
        orch = OrchestratorService(session, queue)

        task = await orch.get_task(TASK_ID)
        if not task:
            print(f"Task '{TASK_ID}' not found. Run: make migrate")
            sys.exit(1)

        print(f"→ Triggering task '{TASK_ID}' (high-value payment, requires approval)")
        run = await orch.trigger(
            task_id=TASK_ID,
            payload={
                "amount": 5000,
                "currency": "USD",
                "to": "vendor@acme.com",
            },
            agent_id=AGENT_ID,
            tags=["demo"],
            metadata={"source": "demo_orchestrator_flow"},
        )
        await session.commit()
        run_id = run.id
        print(f"  Run ID: {run_id}")
        print(f"  Queue depth: {await queue.get_queue_depth()}")
        print()
        print("Ensure worker is running: make worker")
        print("Watching run progress…")
        print()

        last_status = None
        while time.monotonic() - started < MAX_WAIT_SECONDS:
            async with async_session_factory() as poll_session:
                current = await poll_session.get(
                    TaskRun,
                    run_id,
                    options=[selectinload(TaskRun.steps)],
                )
                if not current:
                    print("Run disappeared")
                    sys.exit(1)

                if current.status != last_status:
                    print(f"  [{time.monotonic() - started:5.1f}s] {_fmt_run(current)}")
                    last_status = current.status

                if current.status == RunStatus.WAITING_APPROVAL.value:
                    await _auto_approve_pending(poll_session, redis, current)

                if RunStatus(current.status).is_terminal:
                    if current.status == RunStatus.COMPLETED.value:
                        print()
                        print("✓ Run completed")
                        if current.output:
                            print(f"  Output: {current.output}")
                        sys.exit(0)
                    print()
                    print(f"✗ Run ended: {current.status}")
                    if current.error:
                        print(f"  Error: {current.error}")
                    sys.exit(1)

            await asyncio.sleep(POLL_INTERVAL)

    print(f"Timed out after {MAX_WAIT_SECONDS}s — is `make worker` running?")
    sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nInterrupted")
