"""Memory governance — sessions, context refs, assertions, provenance."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_sessions",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agents.id"), nullable=False),
        sa.Column("harness", sa.String(64)),
        sa.Column("status", sa.String(32), server_default="active"),
        sa.Column("memory_risk_score", sa.Float()),
        sa.Column("turn_count", sa.Integer(), server_default="0"),
        sa.Column("session_metadata", postgresql.JSONB(), server_default="{}"),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_agent_sessions_agent_id", "agent_sessions", ["agent_id"])

    op.create_table(
        "memory_context_refs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agents.id"), nullable=False),
        sa.Column("session_id", sa.String(128), nullable=False),
        sa.Column("trace_id", sa.String(128)),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("token_estimate", sa.Integer()),
        sa.Column("turn_index", sa.Integer()),
        sa.Column("pii_labels", postgresql.JSONB(), server_default="[]"),
        sa.Column("sensitivity", sa.String(32)),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_memory_context_refs_agent_id", "memory_context_refs", ["agent_id"])
    op.create_index("ix_memory_context_refs_session_id", "memory_context_refs", ["session_id"])
    op.create_index("ix_memory_context_refs_trace_id", "memory_context_refs", ["trace_id"])
    op.create_index("ix_memory_context_session_turn", "memory_context_refs", ["session_id", "turn_index"])

    op.create_table(
        "memory_assertions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agents.id"), nullable=False),
        sa.Column("domain", sa.String(64)),
        sa.Column("claim", sa.Text(), nullable=False),
        sa.Column("claim_hash", sa.String(64), nullable=False),
        sa.Column("confidence", sa.Float(), server_default="0.5"),
        sa.Column("trust_score", sa.Float(), server_default="0.5"),
        sa.Column("decay_class", sa.String(16), server_default="normal"),
        sa.Column("provenance", postgresql.JSONB(), server_default="{}"),
        sa.Column("verification", sa.String(32), server_default="unverified"),
        sa.Column("verified_by", postgresql.JSONB(), server_default="[]"),
        sa.Column("superseded_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("memory_assertions.id")),
        sa.Column("policy_decision", sa.String(32)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("last_verified_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_memory_assertions_agent_id", "memory_assertions", ["agent_id"])
    op.create_index("ix_memory_assertions_claim_hash", "memory_assertions", ["claim_hash"])

    op.create_table(
        "action_memory_refs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("action_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("actions.id"), nullable=False),
        sa.Column("ref_type", sa.String(16), nullable=False),
        sa.Column("ref_id", postgresql.UUID(as_uuid=True)),
        sa.Column("external_uri", sa.String(512)),
        sa.Column("retrieval_score", sa.Float()),
        sa.Column("trust_score_at_use", sa.Float()),
    )
    op.create_index("ix_action_memory_refs_action_id", "action_memory_refs", ["action_id"])

    op.create_table(
        "memory_write_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agents.id"), nullable=False),
        sa.Column("write_type", sa.String(32), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("context_ref_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("memory_context_refs.id")),
        sa.Column("decision", sa.String(32)),
        sa.Column("risk_score", sa.Float()),
        sa.Column("approval_id", postgresql.UUID(as_uuid=True)),
        sa.Column("assertion_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("memory_assertions.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_memory_write_requests_agent_id", "memory_write_requests", ["agent_id"])


def downgrade() -> None:
    op.drop_table("memory_write_requests")
    op.drop_table("action_memory_refs")
    op.drop_table("memory_assertions")
    op.drop_table("memory_context_refs")
    op.drop_table("agent_sessions")
