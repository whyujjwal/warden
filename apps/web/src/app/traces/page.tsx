import Link from "next/link";
import { warden } from "@/lib/api";
import type { TraceNode } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { RiskBar } from "@/components/RiskBar";
import { formatDate, statusBadge } from "@/lib/utils";

export const dynamic = "force-dynamic";

export default async function TracesPage() {
  let traces: TraceNode[] = [];
  let error: string | null = null;
  try {
    traces = await warden.traces(50);
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  return (
    <>
      <PageHeader
        title="Agent Traces"
        description="Multi-step agent runs grouped by trace_id — see the whole thought chain"
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      {traces.length === 0 ? (
        <div className="panel px-6 py-16 text-center">
          <p className="font-mono text-warden-muted">No traces yet</p>
          <p className="mt-2 text-sm text-warden-muted">
            Agents that pass <code className="font-mono">trace_id</code> on action requests will appear here.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {traces.map((t, i) => (
            <Link
              key={t.trace_id}
              href={`/traces/${t.trace_id}`}
              className="panel block animate-slide-up p-5 opacity-0 transition-colors hover:border-warden-accent/40"
              style={{ animationDelay: `${i * 40}ms`, animationFillMode: "forwards" }}
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-mono text-sm text-warden-info">{t.trace_id.slice(0, 16)}…</p>
                  <p className="mt-1 font-mono text-xs text-warden-muted">
                    Agent {t.agent_id.slice(0, 13)}… · {t.actions.length} action
                    {t.actions.length === 1 ? "" : "s"}
                  </p>
                </div>
                <div className="flex items-center gap-4">
                  <RiskBar score={Math.min(1, t.total_risk / Math.max(1, t.actions.length))} />
                  <span className="font-mono text-xs text-warden-muted">
                    Σ {t.total_risk.toFixed(2)}
                  </span>
                </div>
              </div>

              <div className="mt-3 flex flex-wrap gap-1.5">
                {Object.entries(t.decisions).map(([decision, count]) => (
                  <span key={decision} className={statusBadge(decision)}>
                    {decision} × {count}
                  </span>
                ))}
              </div>

              <p className="mt-3 text-xs text-warden-muted">
                {formatDate(t.started_at)} → {formatDate(t.ended_at)}
              </p>
            </Link>
          ))}
        </div>
      )}
    </>
  );
}
