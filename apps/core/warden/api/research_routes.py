"""Research API — taxonomy, evaluation, reports."""

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from warden.db.models import (
    AgentSession,
    AuditEvent,
    EvaluationRun,
    MemoryAssertion,
    MemoryContextRef,
)
from warden.db.session import get_session as get_db_session
from warden.evaluation.runner import EvaluationRunner
from warden.evaluation.scenarios import SCENARIOS
from warden.reports.generator import ReportGenerator
from warden.threats.taxonomy import EVENT_TO_THREATS, get_taxonomy_matrix

router = APIRouter(prefix="/v1", tags=["research"])


class EvaluationRunRequest(BaseModel):
    base_url: str = "http://localhost:8001"
    scenario_ids: list[str] | None = None


class EvaluationRunSummary(BaseModel):
    id: UUID
    harness: str
    passed: bool
    metrics: dict
    scenario_results: list
    duration_ms: int | None
    created_at: str | None


@router.get("/research/taxonomy")
async def get_taxonomy() -> dict:
    return get_taxonomy_matrix()


@router.get("/research/taxonomy/live")
async def get_taxonomy_live(
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """Taxonomy with live audit event counts per threat."""
    matrix = get_taxonomy_matrix()
    event_counts: dict[str, int] = {}
    for event_type in EVENT_TO_THREATS:
        c = await session.scalar(
            select(func.count()).select_from(AuditEvent).where(AuditEvent.event_type == event_type)
        )
        event_counts[event_type] = c or 0

    threat_counts: dict[str, int] = {}
    for threat_id in {t["id"] for t in matrix["intrinsic"] + matrix["extrinsic"]}:
        threat_counts[threat_id] = 0
    for evt, tids in EVENT_TO_THREATS.items():
        for tid in tids:
            threat_counts[tid] = threat_counts.get(tid, 0) + event_counts.get(evt, 0)

    return {**matrix, "event_counts": event_counts, "threat_activity": threat_counts}


@router.get("/dashboard/memory-stats")
async def memory_dashboard_stats(
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    gen = ReportGenerator(session)
    stats = await gen._memory_stats()
    sessions_high_risk = await session.scalar(
        select(func.count())
        .select_from(AgentSession)
        .where(AgentSession.memory_risk_score >= 0.6)
    )
    disputed = await session.scalar(
        select(func.count())
        .select_from(MemoryAssertion)
        .where(MemoryAssertion.verification == "disputed", MemoryAssertion.superseded_by.is_(None))
    )
    return {
        **stats,
        "high_risk_sessions": sessions_high_risk or 0,
        "disputed_assertions": disputed or 0,
    }


@router.get("/evaluation/scenarios")
async def list_scenarios() -> list[dict]:
    return [
        {
            "id": s.id,
            "name": s.name,
            "threat_id": s.threat_id,
            "trustagent_section": s.trustagent_section,
            "tags": s.tags,
            "step_count": len(s.steps),
        }
        for s in SCENARIOS
    ]


@router.post("/evaluation/runs", response_model=EvaluationRunSummary)
async def run_evaluation(
    body: EvaluationRunRequest,
    session: AsyncSession = Depends(get_db_session),
) -> EvaluationRunSummary:
    scenarios = SCENARIOS
    if body.scenario_ids:
        scenarios = [s for s in SCENARIOS if s.id in body.scenario_ids]
        if not scenarios:
            raise HTTPException(status_code=400, detail="No matching scenarios")

    runner = EvaluationRunner(base_url=body.base_url)
    result = await runner.run_all(scenarios)

    row = EvaluationRun(
        id=UUID(result.run_id),
        harness="trustagent",
        agent_id=UUID(result.agent_id),
        passed=result.passed,
        metrics=result.metrics,
        scenario_results=result.scenario_results,
        step_results=[
            {
                "scenario_id": s.scenario_id,
                "op": s.op,
                "passed": s.passed,
                "latency_ms": s.latency_ms,
                "error": s.error,
            }
            for s in result.step_results
        ],
        duration_ms=result.duration_ms,
    )
    session.add(row)
    await session.commit()

    return EvaluationRunSummary(
        id=row.id,
        harness=row.harness,
        passed=row.passed,
        metrics=row.metrics,
        scenario_results=row.scenario_results,
        duration_ms=row.duration_ms,
        created_at=row.created_at.isoformat() if row.created_at else None,
    )


@router.get("/evaluation/runs", response_model=list[EvaluationRunSummary])
async def list_evaluation_runs(
    limit: int = 20,
    session: AsyncSession = Depends(get_db_session),
) -> list[EvaluationRunSummary]:
    result = await session.execute(
        select(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(limit)
    )
    rows = []
    for r in result.scalars().all():
        rows.append(
            EvaluationRunSummary(
                id=r.id,
                harness=r.harness,
                passed=r.passed,
                metrics=r.metrics,
                scenario_results=r.scenario_results,
                duration_ms=r.duration_ms,
                created_at=r.created_at.isoformat() if r.created_at else None,
            )
        )
    return rows


@router.get("/reports/experiment/latest")
async def latest_experiment_report(
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    gen = ReportGenerator(session)
    report = await gen.experiment_summary()
    report["threat_event_counts"] = await gen.threat_event_counts()
    return report


@router.get("/reports/experiment/{run_id}")
async def experiment_report_by_run(
    run_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    gen = ReportGenerator(session)
    report = await gen.experiment_summary(run_id=run_id)
    report["threat_event_counts"] = await gen.threat_event_counts()
    return report
