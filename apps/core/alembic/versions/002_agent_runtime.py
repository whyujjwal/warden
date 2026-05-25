"""Agent runtime: idempotency, trace, reasoning, risk, callbacks."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("actions", sa.Column("parent_trace_id", sa.String(128)))
    op.add_column("actions", sa.Column("session_id", sa.String(128)))
    op.add_column("actions", sa.Column("reasoning", sa.Text()))
    op.add_column("actions", sa.Column("risk_score", sa.Float()))
    op.add_column("actions", sa.Column("idempotency_key", sa.String(128)))
    op.add_column("actions", sa.Column("decision", sa.String(32)))

    op.create_index("ix_actions_trace_id", "actions", ["trace_id"])
    op.create_index("ix_actions_parent_trace_id", "actions", ["parent_trace_id"])
    op.create_index("ix_actions_session_id", "actions", ["session_id"])
    op.create_unique_constraint(
        "uq_actions_agent_idem", "actions", ["agent_id", "idempotency_key"]
    )

    op.add_column("approval_requests", sa.Column("callback_url", sa.String(1024)))
    op.add_column("approval_requests", sa.Column("callback_secret", sa.String(128)))
    op.add_column("approval_requests", sa.Column("callback_status", sa.String(32)))
    op.add_column(
        "approval_requests",
        sa.Column("callback_attempts", sa.Integer(), server_default="0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("approval_requests", "callback_attempts")
    op.drop_column("approval_requests", "callback_status")
    op.drop_column("approval_requests", "callback_secret")
    op.drop_column("approval_requests", "callback_url")

    op.drop_constraint("uq_actions_agent_idem", "actions", type_="unique")
    op.drop_index("ix_actions_session_id", table_name="actions")
    op.drop_index("ix_actions_parent_trace_id", table_name="actions")
    op.drop_index("ix_actions_trace_id", table_name="actions")
    op.drop_column("actions", "decision")
    op.drop_column("actions", "idempotency_key")
    op.drop_column("actions", "risk_score")
    op.drop_column("actions", "reasoning")
    op.drop_column("actions", "session_id")
    op.drop_column("actions", "parent_trace_id")
