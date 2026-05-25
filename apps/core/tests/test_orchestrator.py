"""Orchestrator service tests."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from warden.orchestrator.queue import RunQueue
from warden.orchestrator.service import OrchestratorService
from warden.orchestrator.status import RunStatus, StepStatus
from warden.policy.engine import Decision, PolicyEngine


class TestRunStatus:
    def test_terminal_states(self):
        assert RunStatus.COMPLETED.is_terminal
        assert RunStatus.FAILED.is_terminal
        assert not RunStatus.EXECUTING.is_terminal

    def test_step_status_values(self):
        assert StepStatus.PENDING.value == "pending"
        assert StepStatus.WAITING_APPROVAL.value == "waiting_approval"


class TestRunQueue:
    @pytest.mark.asyncio
    async def test_enqueue_publishes_event(self):
        redis = AsyncMock()
        redis.xadd = AsyncMock(return_value="1234-0")
        redis.publish = AsyncMock()
        queue = RunQueue(redis)

        msg_id = await queue.enqueue(run_id=uuid4(), task_id="payment-flow", priority=1)

        assert msg_id == "1234-0"
        redis.xadd.assert_awaited_once()
        assert redis.publish.await_count >= 1

    @pytest.mark.asyncio
    async def test_concurrency_limit(self):
        redis = AsyncMock()
        redis.incr = AsyncMock(side_effect=[11, 10])
        redis.decr = AsyncMock()
        queue = RunQueue(redis)

        assert await queue.acquire_concurrency("default", 10) is False
        redis.decr.assert_awaited_once()
        assert await queue.acquire_concurrency("default", 10) is True


class TestOrchestratorService:
    @pytest.mark.asyncio
    async def test_trigger_run_idempotency(self):
        db = AsyncMock()
        task = MagicMock()
        task.retry_config = {"max_attempts": 3}
        task.queue_config = {"name": "default", "concurrency_limit": 10}
        task.steps = []

        existing_run = MagicMock()
        existing_run.id = uuid4()

        svc = OrchestratorService(db, queue=None)
        svc.get_task = AsyncMock(return_value=task)
        db.execute = AsyncMock(
            return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=existing_run))
        )

        run = await svc.trigger_run(
            task_id="payment-flow",
            payload={"amount": 50},
            idempotency_key="idem-1",
        )
        assert run is existing_run
        db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_execute_step_gates_action(self):
        run_id = uuid4()
        step_id = uuid4()
        agent_id = uuid4()

        run = MagicMock()
        run.id = run_id
        run.payload = {"amount": 5000}
        run.trace_id = "trace-1"
        run.status = RunStatus.EXECUTING.value

        step = MagicMock()
        step.id = step_id
        step.step_index = 0
        step.step_name = "send-payment"
        step.input_data = {"action_type": "payment.send", "payload": {}}
        step.status = StepStatus.PENDING.value

        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.commit = AsyncMock()

        svc = OrchestratorService(db, queue=None)
        svc.get_run = AsyncMock(return_value=run)
        svc.mark_waiting_approval = AsyncMock(return_value=run)
        svc.mark_failed = AsyncMock(return_value=run)

        policy_engine = PolicyEngine()
        approvals = AsyncMock()
        approval = MagicMock()
        approval.id = uuid4()
        approvals.create_request = AsyncMock(return_value=approval)

        with patch("warden.orchestrator.service.AuditLedger") as mock_ledger:
            mock_ledger.return_value.append = AsyncMock()
            result = await svc.execute_step(
                run_id,
                step,
                policy_engine=policy_engine,
                approvals=approvals,
                agent_id=agent_id,
            )

        assert result is run
        approvals.create_request.assert_awaited_once()
        svc.mark_waiting_approval.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_execute_step_allows_log_only(self):
        run_id = uuid4()
        agent_id = uuid4()

        run = MagicMock()
        run.id = run_id
        run.payload = {"amount": 50}
        run.trace_id = "trace-2"
        run.status = RunStatus.EXECUTING.value

        step = MagicMock()
        step.id = uuid4()
        step.step_index = 0
        step.step_name = "send-payment"
        step.input_data = {"action_type": "payment.send", "payload": {}}
        step.status = StepStatus.PENDING.value

        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.commit = AsyncMock()

        svc = OrchestratorService(db, queue=None)
        svc.get_run = AsyncMock(return_value=run)

        with patch("warden.orchestrator.service.AuditLedger") as mock_ledger:
            mock_ledger.return_value.append = AsyncMock()
            await svc.execute_step(
                run_id,
                step,
                policy_engine=PolicyEngine(),
                approvals=AsyncMock(),
                agent_id=agent_id,
            )

        assert step.status == StepStatus.COMPLETED.value
        assert step.output_data["decision"] == Decision.LOG_ONLY.value

    @pytest.mark.asyncio
    async def test_delay_sets_delayed_status(self):
        db = AsyncMock()
        task = MagicMock()
        task.retry_config = {"max_attempts": 3}
        task.queue_config = {"name": "default", "concurrency_limit": 10}
        task.steps = [{"name": "notify", "action_type": "notification.send"}]

        svc = OrchestratorService(db, queue=None)
        svc.get_task = AsyncMock(return_value=task)
        db.execute = AsyncMock(
            return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=None))
        )
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        run_obj = MagicMock()
        run_obj.id = uuid4()
        run_obj.status = RunStatus.DELAYED.value

        def capture_add(obj):
            if hasattr(obj, "delay_until"):
                run_obj.status = obj.status
                run_obj.delay_until = obj.delay_until

        db.add.side_effect = capture_add

        await svc.trigger_run(
            task_id="notify-vendor",
            payload={"vendor": "acme"},
            delay_seconds=60,
        )

        assert run_obj.status == RunStatus.DELAYED.value
        assert run_obj.delay_until is not None

    def test_event_filter_match(self):
        assert OrchestratorService._event_matches_filter({"type": "invoice"}, {"type": "invoice"})
        assert not OrchestratorService._event_matches_filter({"type": "invoice"}, {"type": "payment"})

    def test_event_filter_empty(self):
        assert OrchestratorService._event_matches_filter({"any": "data"}, {})

    def test_next_cron(self):
        base = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
        nxt = OrchestratorService._next_cron("0 * * * *", base=base)
        assert nxt > base
        assert nxt - base <= timedelta(hours=1)
