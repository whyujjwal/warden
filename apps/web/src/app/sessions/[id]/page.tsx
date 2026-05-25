import Link from "next/link";
import { notFound } from "next/navigation";
import { warden } from "@/lib/api";
import type { ContextRef, SessionMemoryRisk, SessionSummary } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { RiskBar } from "@/components/RiskBar";
import { cn, formatDate, statusBadge, truncateHash } from "@/lib/utils";

export const dynamic = "force-dynamic";

function riskLevelBadge(level: string) {
  const base =
    "inline-flex items-center rounded px-2 py-0.5 text-xs font-mono uppercase tracking-wider";
  switch (level) {
    case "low":
      return cn(base, "bg-emerald-950/60 text-warden-success border border-emerald-800/40");
    case "medium":
      return cn(base, "bg-amber-950/60 text-warden-accent border border-amber-800/40");
    case "high":
      return cn(base, "bg-red-950/60 text-warden-danger border border-red-800/40");
    default:
      return cn(base, "bg-slate-900/60 text-warden-muted border border-warden-border");
  }
}

export default async function SessionDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  let session: SessionSummary;
  let risk: SessionMemoryRisk;
  let contextRefs: ContextRef[] = [];
  try {
    [session, risk, contextRefs] = await Promise.all([
      warden.getSession(id),
      warden.getSessionMemoryRisk(id),
      warden.listSessionContextRefs(id),
    ]);
  } catch {
    notFound();
  }

  const sortedRefs = [...contextRefs].sort((a, b) => {
    const turnA = a.turn_index ?? -1;
    const turnB = b.turn_index ?? -1;
    if (turnA !== turnB) return turnA - turnB;
    return (a.created_at ?? "").localeCompare(b.created_at ?? "");
  });

  return (
    <>
      <PageHeader
        title="Session"
        description={`${id} · ${session.turn_count} turn${session.turn_count === 1 ? "" : "s"}`}
        actions={
          <Link href={`/agents/${session.agent_id}`} className="btn-ghost">
            View Agent
          </Link>
        }
      />

      <div className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Memory Risk</p>
          <div className="mt-3">
            <RiskBar score={session.memory_risk_score} />
          </div>
          <p className="mt-2 font-mono text-2xl">
            {(session.memory_risk_score ?? 0).toFixed(3)}
          </p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Risk Level</p>
          <div className="mt-3">
            <span className={riskLevelBadge(risk.risk_level)}>{risk.risk_level}</span>
          </div>
          <p className="mt-3 text-sm text-warden-muted">
            Recommendation:{" "}
            <span className={risk.recommendation === "ok" ? "text-warden-success" : "text-warden-accent"}>
              {risk.recommendation}
            </span>
          </p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Misuse Risk</p>
          <p className="mt-2 font-mono text-2xl">{risk.misuse_risk.toFixed(3)}</p>
          <p className="mt-2 text-xs text-warden-muted">
            Derived from turn count + memory risk
          </p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Status</p>
          <div className="mt-3">
            <span className={statusBadge(session.status)}>{session.status}</span>
          </div>
          {session.harness && (
            <p className="mt-3 font-mono text-xs text-warden-muted">Harness: {session.harness}</p>
          )}
        </div>
      </div>

      <div className="mb-8 grid gap-4 sm:grid-cols-3">
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Turn Count</p>
          <p className="mt-2 font-mono text-2xl">{session.turn_count}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Context Refs</p>
          <p className="mt-2 font-mono text-2xl">{session.context_ref_count}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Assertions</p>
          <p className="mt-2 font-mono text-2xl">{session.assertion_count}</p>
        </div>
      </div>

      <div className="panel p-5">
        <p className="text-xs uppercase tracking-widest text-warden-muted">Memory Risk Breakdown</p>
        <div className="mt-4 space-y-3">
          <div className="flex items-center justify-between gap-4 rounded border border-warden-border bg-warden-bg px-4 py-3">
            <span className="text-sm text-warden-muted">Session memory risk score</span>
            <RiskBar score={risk.memory_risk_score} />
          </div>
          <div className="flex items-center justify-between gap-4 rounded border border-warden-border bg-warden-bg px-4 py-3">
            <span className="text-sm text-warden-muted">Misuse risk (turns × risk)</span>
            <RiskBar score={risk.misuse_risk} />
          </div>
          <div className="flex items-center justify-between gap-4 rounded border border-warden-border bg-warden-bg px-4 py-3">
            <span className="text-sm text-warden-muted">Context references tracked</span>
            <span className="font-mono text-sm tabular-nums">{risk.context_ref_count}</span>
          </div>
        </div>
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Timeline</p>
          <p className="mt-3 text-sm text-warden-text">
            Started {formatDate(session.started_at)}
            <br />
            <span className="text-warden-muted">
              {session.ended_at ? `Ended ${formatDate(session.ended_at)}` : "Still active"}
            </span>
          </p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Agent</p>
          <Link
            href={`/agents/${session.agent_id}`}
            className="mt-3 block font-mono text-sm text-warden-info hover:text-warden-accent"
          >
            {session.agent_id}
          </Link>
        </div>
      </div>

      {Object.keys(session.session_metadata).length > 0 && (
        <pre className="panel mt-6 overflow-x-auto p-5 font-mono text-[11px] leading-relaxed text-warden-muted">
          {JSON.stringify(session.session_metadata, null, 2)}
        </pre>
      )}

      <section className="mt-8">
        <h2 className="mb-4 font-mono text-sm uppercase tracking-widest text-warden-muted">
          Context Refs Timeline
        </h2>
        {sortedRefs.length === 0 ? (
          <div className="panel px-6 py-12 text-center">
            <p className="font-mono text-warden-muted">No context refs registered</p>
            <p className="mt-2 text-sm text-warden-muted">
              Working-memory snapshots appear here when agents register context via the API.
            </p>
          </div>
        ) : (
          <div className="relative space-y-0">
            <div className="absolute bottom-0 left-[19px] top-0 w-px bg-warden-border" />
            {sortedRefs.map((ref) => (
              <div key={ref.id} className="relative flex gap-4 pb-6 last:pb-0">
                <div className="relative z-10 flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-warden-border bg-warden-surface font-mono text-xs text-warden-accent">
                  {ref.turn_index ?? "·"}
                </div>
                <div className="panel min-w-0 flex-1 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-mono text-xs text-warden-muted">
                        Turn {ref.turn_index ?? "—"} · {truncateHash(ref.content_hash, 20)}
                      </p>
                      <p className="mt-1 font-mono text-[10px] text-warden-muted">{ref.id}</p>
                    </div>
                    <span className="text-xs text-warden-muted">{formatDate(ref.created_at)}</span>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {ref.sensitivity && (
                      <span className="rounded bg-amber-950/40 px-2 py-0.5 font-mono text-[10px] uppercase text-warden-accent">
                        {ref.sensitivity}
                      </span>
                    )}
                    {ref.pii_labels.map((label) => (
                      <span
                        key={label}
                        className="rounded bg-red-950/40 px-2 py-0.5 font-mono text-[10px] uppercase text-warden-danger"
                      >
                        {label}
                      </span>
                    ))}
                    {ref.token_estimate != null && (
                      <span className="rounded bg-warden-bg px-2 py-0.5 font-mono text-[10px] text-warden-muted">
                        ~{ref.token_estimate} tokens
                      </span>
                    )}
                    {ref.expires_at && (
                      <span className="rounded bg-warden-bg px-2 py-0.5 font-mono text-[10px] text-warden-muted">
                        expires {formatDate(ref.expires_at)}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </>
  );
}
