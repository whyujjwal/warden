import Link from "next/link";
import { notFound } from "next/navigation";
import { warden } from "@/lib/api";
import type { TraceNode } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { RiskBar } from "@/components/RiskBar";
import { formatDate, statusBadge } from "@/lib/utils";

export const dynamic = "force-dynamic";

export default async function TraceDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  let trace: TraceNode;
  try {
    trace = await warden.trace(id);
  } catch {
    notFound();
  }

  return (
    <>
      <PageHeader
        title="Trace"
        description={`${id} · ${trace.actions.length} actions`}
        actions={
          <Link href={`/agents/${trace.agent_id}`} className="btn-ghost">
            View Agent
          </Link>
        }
      />

      <div className="grid gap-4 sm:grid-cols-3 mb-8">
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Total Risk</p>
          <p className="mt-2 font-mono text-2xl">{trace.total_risk.toFixed(3)}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Duration</p>
          <p className="mt-2 text-sm text-warden-text">
            {formatDate(trace.started_at)}
            <br />
            <span className="text-warden-muted">→ {formatDate(trace.ended_at)}</span>
          </p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Decisions</p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {Object.entries(trace.decisions).map(([k, v]) => (
              <span key={k} className={statusBadge(k)}>
                {k} × {v}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="relative space-y-4 pl-6">
        <div className="absolute left-2 top-2 bottom-2 w-px bg-warden-border" />
        {trace.actions.map((a, i) => (
          <div
            key={a.id}
            className="panel relative animate-slide-up p-5 opacity-0"
            style={{ animationDelay: `${i * 60}ms`, animationFillMode: "forwards" }}
          >
            <span className="absolute -left-[1.4rem] top-7 h-3 w-3 rounded-full border-2 border-warden-bg bg-warden-accent" />
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs text-warden-muted">#{i + 1}</span>
                  <code className="font-mono text-sm text-warden-accent">{a.type}</code>
                  {a.decision && (
                    <span className={statusBadge(a.decision)}>{a.decision}</span>
                  )}
                </div>
                {a.reasoning && (
                  <p className="mt-2 text-sm italic text-warden-muted">“{a.reasoning}”</p>
                )}
              </div>
              <div className="flex flex-col items-end gap-2">
                <RiskBar score={a.risk_score} />
                <span className="font-mono text-[10px] text-warden-muted">
                  {formatDate(a.proposed_at)}
                </span>
              </div>
            </div>
            <pre className="mt-3 overflow-x-auto rounded border border-warden-border bg-warden-bg p-2 font-mono text-[11px] text-warden-muted">
              {JSON.stringify(a.payload, null, 2)}
            </pre>
          </div>
        ))}
      </div>
    </>
  );
}
