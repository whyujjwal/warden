"""Orchestrator tables — task definitions, runs, schedules, wait tokens."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_TASKS = [
    {
        "id": "payment-flow",
        "name": "Payment Flow",
        "description": "Validate and send payment with finance notification",
        "handler_type": "inline",
        "retry_config": {"max_attempts": 3},
        "queue_config": {"name": "default", "concurrency_limit": 10},
        "steps": [
            {"name": "validate", "action_type": "payment.validate", "payload": {}},
            {"name": "send-payment", "action_type": "payment.send", "payload": {}},
            {
                "name": "notify-finance",
                "action_type": "notification.send",
                "payload": {"channel": "finance"},
            },
        ],
        "active": True,
    },
    {
        "id": "notify-vendor",
        "name": "Notify Vendor",
        "description": "Send governed notification to vendor",
        "handler_type": "inline",
        "retry_config": {"max_attempts": 3},
        "queue_config": {"name": "default", "concurrency_limit": 10},
        "steps": [
            {
                "name": "notify",
                "action_type": "notification.send",
                "payload": {"recipient": "vendor"},
            },
        ],
        "active": True,
    },
]


def upgrade() -> None:
    op.create_table(
        "task_definitions",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), server_default=""),
        sa.Column("retry_config", postgresql.JSONB(), server_default="{}"),
        sa.Column("queue_config", postgresql.JSONB(), server_default="{}"),
        sa.Column("steps", postgresql.JSONB(), server_default="[]"),
        sa.Column("handler_type", sa.String(64), server_default="inline"),
        sa.Column("webhook_url", sa.String(1024)),
        sa.Column("active", sa.Boolean(), server_default="true"),
        sa.Column("machine", sa.String(64), server_default="default"),
        sa.Column("max_duration_seconds", sa.Integer()),
        sa.Column("ttl_seconds", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "task_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "task_id",
            sa.String(128),
            sa.ForeignKey("task_definitions.id"),
            nullable=False,
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("payload", postgresql.JSONB(), server_default="{}"),
        sa.Column("output", postgresql.JSONB()),
        sa.Column("error", sa.Text()),
        sa.Column("attempt", sa.Integer(), server_default="1"),
        sa.Column("max_attempts", sa.Integer(), server_default="3"),
        sa.Column("idempotency_key", sa.String(128)),
        sa.Column("delay_until", sa.DateTime(timezone=True)),
        sa.Column("tags", postgresql.JSONB(), server_default="[]"),
        sa.Column("metadata", postgresql.JSONB(), server_default="{}"),
        sa.Column("trace_id", sa.String(128)),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agents.id")),
        sa.Column("priority", sa.Integer(), server_default="0"),
        sa.Column("queue_name", sa.String(64), server_default="default"),
        sa.Column("checkpoint", postgresql.JSONB()),
        sa.Column("scheduled_at", sa.DateTime(timezone=True)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_task_runs_task_id", "task_runs", ["task_id"])
    op.create_index("ix_task_runs_status", "task_runs", ["status"])
    op.create_index("ix_task_runs_trace_id", "task_runs", ["trace_id"])
    op.create_index(
        "ix_task_runs_idempotency",
        "task_runs",
        ["task_id", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )

    op.create_table(
        "step_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("task_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("step_index", sa.Integer(), nullable=False),
        sa.Column("step_name", sa.String(255), server_default=""),
        sa.Column("action_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("actions.id")),
        sa.Column(
            "approval_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("approval_requests.id"),
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("input", postgresql.JSONB(), server_default="{}"),
        sa.Column("output", postgresql.JSONB()),
        sa.Column("error", sa.Text()),
    )
    op.create_index("ix_step_runs_run_id", "step_runs", ["run_id"])

    op.create_table(
        "schedules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "task_id",
            sa.String(128),
            sa.ForeignKey("task_definitions.id"),
            nullable=False,
        ),
        sa.Column("cron", sa.String(128), nullable=False),
        sa.Column("timezone", sa.String(64), server_default="UTC"),
        sa.Column("payload", postgresql.JSONB(), server_default="{}"),
        sa.Column("active", sa.Boolean(), server_default="true"),
        sa.Column("deduplication_key", sa.String(128)),
        sa.Column("next_run_at", sa.DateTime(timezone=True)),
        sa.Column("last_run_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_schedules_task_id", "schedules", ["task_id"])
    op.create_index("ix_schedules_next_run_at", "schedules", ["next_run_at"])

    op.create_table(
        "wait_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("task_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "step_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("step_runs.id", ondelete="SET NULL"),
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("timeout_at", sa.DateTime(timezone=True)),
        sa.Column("data", postgresql.JSONB(), server_default="{}"),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_wait_tokens_run_id", "wait_tokens", ["run_id"])

    task_table = sa.table(
        "task_definitions",
        sa.column("id", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("handler_type", sa.String),
        sa.column("retry_config", postgresql.JSONB),
        sa.column("queue_config", postgresql.JSONB),
        sa.column("steps", postgresql.JSONB),
        sa.column("active", sa.Boolean),
    )
    op.bulk_insert(
        task_table,
        [
            {
                "id": t["id"],
                "name": t["name"],
                "description": t["description"],
                "handler_type": t["handler_type"],
                "retry_config": t["retry_config"],
                "queue_config": t["queue_config"],
                "steps": t["steps"],
                "active": t["active"],
            }
            for t in DEFAULT_TASKS
        ],
    )


def downgrade() -> None:
    op.drop_table("wait_tokens")
    op.drop_table("schedules")
    op.drop_table("step_runs")
    op.drop_index("ix_task_runs_idempotency", table_name="task_runs")
    op.drop_index("ix_task_runs_trace_id", table_name="task_runs")
    op.drop_index("ix_task_runs_status", table_name="task_runs")
    op.drop_index("ix_task_runs_task_id", table_name="task_runs")
    op.drop_table("task_runs")
    op.drop_table("task_definitions")
