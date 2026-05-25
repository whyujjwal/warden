"""Inline task run executor — steps call Warden policy/approval for governed actions."""

from __future__ import annotations

import logging
import uuid
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from warden.api.schemas import ActionRequest
from warden.approvals.service import ApprovalService
from warden.db.models import StepRun, TaskDefinition, TaskRun
from warden.orchestrator.queue import RunQueue
from warden.orchestrator.status import RunStatus, StepStatus
from warden.policy.engine import Decision, PolicyEngine

logger = logging.getLogger(__name__)

DEFAULT_AGENT_ID = UUID("550e8400-e29b-41d4-a716-446655440000")


class RunExecutor:
    def __init__(
        self,
        db: AsyncSession,
        redis: aioredis.Redis,
        queue: RunQueue | None = None,
        policy_engine: PolicyEngine | None = None,
    ):
        self.db = db
        self.redis = redis
        self.queue = queue
        self.policy_engine = policy_engine or PolicyEngine()

    async def execute(self, run_id: UUID) -> TaskRun:
        from warden.api.routes import _evaluate_and_persist
        from warden.orchestrator.service import OrchestratorService

        run = await self.db.get(TaskRun, run_id)
        if not run:
            raise ValueError(f"Run not found: {run_id}")

        status = RunStatus(run.status)
        if status.is_terminal:
            return run
        if status in (RunStatus.WAITING, RunStatus.WAITING_APPROVAL, RunStatus.DELAYED):
            return run

        task = await self.db.get(TaskDefinition, run.task_id)
        if not task:
            await self._fail(run_id, f"Task not found: {run.task_id}", retry=False)
            run = await self.db.get(TaskRun, run_id)
            return run  # type: ignore[return-value]

        orch = OrchestratorService(self.db, self.queue)
        await orch.mark_executing(run_id)

        steps_result = await self.db.execute(
            select(StepRun)
            .where(StepRun.run_id == run_id)
            .order_by(StepRun.step_index)
        )
        steps = list(steps_result.scalars().all())
        approvals = ApprovalService(self.db, self.redis)
        trace_id = run.trace_id or str(uuid.uuid4())
        if not run.trace_id:
            run.trace_id = trace_id

        outputs: list[dict[str, Any]] = []

        for step in steps:
            if step.status in (StepStatus.COMPLETED.value, StepStatus.SKIPPED.value):
                continue

            step_input = step.input_data or {}
            action_type = step_input.get("action_type")
            if not action_type:
                step.status = StepStatus.SKIPPED.value
                continue

            step.status = StepStatus.EXECUTING.value
            await self.db.flush()

            merged_payload = {**(run.payload or {}), **(step_input.get("payload") or {})}
            agent_id = run.agent_id or merged_payload.get("agent_id") or DEFAULT_AGENT_ID
            if isinstance(agent_id, str):
                agent_id = UUID(agent_id)

            body = ActionRequest(
                agent_id=agent_id,
                type=action_type,
                payload=merged_payload,
                trace_id=trace_id,
                session_id=merged_payload.get("session_id"),
                reasoning=merged_payload.get("reasoning")
                or f"orchestrator:{run.task_id}:{step.step_name}",
                idempotency_key=f"run-{run.id}-step-{step.step_index}",
            )

            try:
                action, response = await _evaluate_and_persist(
                    body=body,
                    session=self.db,
                    policy_engine=self.policy_engine,
                    approvals=approvals,
                )
            except Exception as exc:
                logger.exception("Step %s failed for run %s", step.step_name, run_id)
                step.status = StepStatus.FAILED.value
                step.error = str(exc)
                await self.db.commit()
                return await orch.mark_failed(run_id, str(exc), retry=True)

            step.action_id = action.id
            step.output_data = {
                "action_id": str(action.id),
                "decision": response.decision.value,
                "approval_id": str(response.approval_id) if response.approval_id else None,
            }

            if response.decision == Decision.BLOCK:
                step.status = StepStatus.FAILED.value
                step.error = response.message
                await self.db.commit()
                return await orch.mark_failed(
                    run_id, f"blocked:{response.message}", retry=False
                )

            if response.decision == Decision.REQUIRE_APPROVAL:
                step.status = StepStatus.WAITING_APPROVAL.value
                step.approval_id = response.approval_id
                await self.db.commit()
                return await orch.mark_waiting_approval(
                    run_id, step.id, response.approval_id  # type: ignore[arg-type]
                )

            step.status = StepStatus.COMPLETED.value
            outputs.append(step.output_data)
            await self.db.flush()

        await self.db.commit()
        return await orch.mark_completed(run_id, output={"steps": outputs})

    async def _fail(self, run_id: UUID, error: str, *, retry: bool) -> None:
        from warden.orchestrator.service import OrchestratorService

        orch = OrchestratorService(self.db, self.queue)
        await orch.mark_failed(run_id, error, retry=retry)
