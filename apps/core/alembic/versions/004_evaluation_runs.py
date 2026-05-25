"""Evaluation runs table for TrustAgent benchmark reproducibility."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "evaluation_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("harness", sa.String(64), server_default="trustagent"),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True)),
        sa.Column("passed", sa.Boolean(), server_default="false"),
        sa.Column("metrics", postgresql.JSONB(), server_default="{}"),
        sa.Column("scenario_results", postgresql.JSONB(), server_default="[]"),
        sa.Column("step_results", postgresql.JSONB(), server_default="[]"),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("evaluation_runs")
