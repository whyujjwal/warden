"""Event triggers — webhook/event ingress to task runs."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "event_triggers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("event_name", sa.String(255), nullable=False, index=True),
        sa.Column(
            "task_id",
            sa.String(128),
            sa.ForeignKey("task_definitions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("filter", postgresql.JSONB, server_default=sa.text("'{}'::jsonb")),
        sa.Column("payload_template", postgresql.JSONB, server_default=sa.text("'{}'::jsonb")),
        sa.Column("active", sa.Boolean, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
    )


def downgrade() -> None:
    op.drop_table("event_triggers")
