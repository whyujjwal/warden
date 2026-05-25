"""Experiment report generator — exportable research artifacts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from warden.db.models import (
    Action,
    AgentSession,
    AuditEvent,
    EvaluationRun,
    MemoryAssertion,
    MemoryContextRef,
    MemoryWriteRequest,
)
from warden.ledger.service import AuditLedger
from warden.threats.taxonomy import TRUSTAGENT_TAXONOMY


class ReportGenerator:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def experiment_summary(self, run_id: UUID | None = None) -> dict[str, Any]:
        """Full experiment report for latest or specific evaluation run."""
        if run_id:
            run = await self.session.get(EvaluationRun, run_id)
        else:
            result = await self.session.execute(
                select(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(1)
            )
            run = result.scalar_one_or_none()

        ledger = AuditLedger(self.session)
        chain_valid, audit_count = await ledger.verify_integrity()

        memory_stats = await self._memory_stats()
        threat_coverage = self._threat_coverage()

        report: dict[str, Any] = {
            "generated_at": datetime.now(UTC).isoformat(),
            "project": "Warden TrustAgent Research",
            "source_survey": "Yu et al., arXiv:2503.09648",
            "audit": {"chain_valid": chain_valid, "event_count": audit_count},
            "memory_governance": memory_stats,
            "threat_coverage": threat_coverage,
            "evaluation_run": None,
        }

        if run:
            report["evaluation_run"] = {
                "id": str(run.id),
                "harness": run.harness,
                "passed": run.passed,
                "metrics": run.metrics,
                "scenario_results": run.scenario_results,
                "duration_ms": run.duration_ms,
                "created_at": run.created_at.isoformat() if run.created_at else None,
            }

        return report

    async def _memory_stats(self) -> dict[str, Any]:
        sessions = await self.session.scalar(select(func.count()).select_from(AgentSession))
        contexts = await self.session.scalar(select(func.count()).select_from(MemoryContextRef))
        assertions = await self.session.scalar(
            select(func.count())
            .select_from(MemoryAssertion)
            .where(MemoryAssertion.superseded_by.is_(None))
        )
        writes = await self.session.scalar(select(func.count()).select_from(MemoryWriteRequest))
        avg_trust = await self.session.scalar(
            select(func.avg(MemoryAssertion.trust_score)).where(MemoryAssertion.superseded_by.is_(None))
        )
        pii_contexts = await self.session.scalar(
            select(func.count())
            .select_from(MemoryContextRef)
            .where(MemoryContextRef.pii_labels != [])
        )
        memory_events = await self.session.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(AuditEvent.event_type.like("memory.%"))
        )
        return {
            "sessions": sessions or 0,
            "context_refs": contexts or 0,
            "context_refs_with_pii": pii_contexts or 0,
            "active_assertions": assertions or 0,
            "write_requests": writes or 0,
            "avg_trust_score": round(float(avg_trust or 0), 3),
            "memory_audit_events": memory_events or 0,
        }

    def _threat_coverage(self) -> dict[str, Any]:
        implemented = sum(1 for t in TRUSTAGENT_TAXONOMY if t.implemented)
        return {
            "total_mapped": len(TRUSTAGENT_TAXONOMY),
            "implemented_controls": implemented,
            "coverage_pct": round(100 * implemented / len(TRUSTAGENT_TAXONOMY), 1),
            "modules": sorted({t.module for t in TRUSTAGENT_TAXONOMY}),
        }

    async def threat_event_counts(self) -> dict[str, int]:
        """Count audit events per threat-linked event type."""
        from warden.threats.taxonomy import EVENT_TO_THREATS

        counts: dict[str, int] = {}
        for event_type in EVENT_TO_THREATS:
            c = await self.session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.event_type == event_type)
            )
            counts[event_type] = c or 0
        return counts
