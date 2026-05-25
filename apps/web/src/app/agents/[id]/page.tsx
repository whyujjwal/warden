import Link from "next/link";
import { notFound } from "next/navigation";
import { warden } from "@/lib/api";
import type { ActionSummary, AgentSummary, RateLimitStatus } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { RiskBar } from "@/components/RiskBar";
import { formatDate, statusBadge } from "@/lib/utils";

export const dynamic = "force-dynamic";

export default async function AgentDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;

  let agent: AgentSummary;
  let actions: ActionSummary[];
  let rl: RateLimitStatus;
  try {
    [agent, actions, rl] = await Promise.all([
      warden.agent(id),
      warden.agentActions(id),
      warden.agentRateLimit(id),
    ]);
  } catch {
    notFound();
  }

  const rlPct = rl.limit > 0 ? Math.min(100, (rl.count / rl.limit) * 100) : 0;
  const rlColor =
    rlPct >= 90 ? "bg-warden-danger" : rlPct >= 70 ? "bg-warden-accent" : "bg-emerald-500";

  return (
    <>
      <PageHeader
        title={agent.name}
        description={`Agent ${agent.id.slice(0, 13)}… · ${agent.environment.toUpperCase()}`}
        actions={
          <>
            <Link href={`/killswitch?agent=${agent.id}`} className="btn-danger">
              Quarantine
            </Link>
            <span className={statusBadge(agent.status)}>{agent.status}</span>
          </>
        }
      />

      <div className="grid gap-4 sm:grid-cols-3 mb-8">
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Total Actions</p>
          <p className="mt-2 font-mono text-2xl">{agent.action_count}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">
            Rate Limit ({rl.window_seconds}s)
          </p>
          <p className="mt-2 font-mono text-2xl tabular-nums">
            {rl.count}
            <span className="text-warden-muted"> / {rl.limit}</span>
          </p>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-warden-border">
            <div className={`h-full transition-all ${rlColor}`} style={{ width: `${rlPct}%` }} />
          </div>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Identity Key</p>
          <p className="mt-2 break-all font-mono text-xs">{agent.identity_key}</p>
        </div>
      </div>

      <h2 className="mb-3 font-mono text-xs uppercase tracking-widest text-warden-muted">
        Recent Actions
      </h2>

      <div className="panel overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-warden-border bg-warden-bg/50 text-left text-xs uppercase tracking-widest text-warden-muted">
              <th className="px-5 py-3">Type</th>
              <th className="px-5 py-3">Decision</th>
              <th className="px-5 py-3">Risk</th>
              <th className="px-5 py-3">Trace</th>
              <th className="px-5 py-3">Reasoning</th>
              <th className="px-5 py-3">Time</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-warden-border">
            {actions.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-5 py-10 text-center text-warden-muted">
                  No actions yet
                </td>
              </tr>
            ) : (
              actions.map((a) => (
                <tr key={a.id} className="hover:bg-warden-border/10">
                  <td className="px-5 py-3 font-mono text-warden-accent">{a.type}</td>
                  <td className="px-5 py-3">
                    {a.decision && (
                      <span className={statusBadge(a.decision)}>{a.decision}</span>
                    )}
                  </td>
                  <td className="px-5 py-3">
                    <RiskBar score={a.risk_score} />
                  </td>
                  <td className="px-5 py-3">
                    {a.trace_id && (
                      <Link
                        href={`/traces/${a.trace_id}`}
                        className="font-mono text-xs text-warden-info hover:underline"
                      >
                        {a.trace_id.slice(0, 8)}…
                      </Link>
                    )}
                  </td>
                  <td className="px-5 py-3 max-w-xs truncate text-xs text-warden-muted">
                    {a.reasoning || "—"}
                  </td>
                  <td className="px-5 py-3 text-xs text-warden-muted">
                    {formatDate(a.proposed_at)}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
