import Link from "next/link";
import { warden } from "@/lib/api";
import type { SessionSummary } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { RiskBar } from "@/components/RiskBar";
import { formatDate, statusBadge } from "@/lib/utils";

export const dynamic = "force-dynamic";

export default async function SessionsPage() {
  let sessions: SessionSummary[] = [];
  let error: string | null = null;
  try {
    sessions = await warden.listSessions(undefined, 50);
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  return (
    <>
      <PageHeader
        title="Agent Sessions"
        description="Session-scoped memory governance — track risk scores and turn counts per harness run"
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      {sessions.length === 0 ? (
        <div className="panel px-6 py-16 text-center">
          <p className="font-mono text-warden-muted">No sessions yet</p>
          <p className="mt-2 text-sm text-warden-muted">
            Sessions are created when agents register context via{" "}
            <code className="font-mono">session_id</code> on memory or action requests.
          </p>
        </div>
      ) : (
        <div className="panel overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-warden-border bg-warden-bg/50 text-left text-xs uppercase tracking-widest text-warden-muted">
                <th className="px-5 py-3">Session</th>
                <th className="px-5 py-3">Agent</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Memory Risk</th>
                <th className="px-5 py-3">Turns</th>
                <th className="px-5 py-3">Context Refs</th>
                <th className="px-5 py-3">Assertions</th>
                <th className="px-5 py-3">Started</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-warden-border">
              {sessions.map((s) => (
                <tr key={s.id} className="hover:bg-warden-border/10">
                  <td className="px-5 py-4">
                    <Link href={`/sessions/${s.id}`} className="hover:text-warden-accent">
                      <p className="font-mono text-sm text-warden-info">{s.id.slice(0, 16)}…</p>
                      {s.harness && (
                        <p className="mt-0.5 font-mono text-xs text-warden-muted">{s.harness}</p>
                      )}
                    </Link>
                  </td>
                  <td className="px-5 py-4">
                    <Link
                      href={`/agents/${s.agent_id}`}
                      className="font-mono text-xs text-warden-muted hover:text-warden-accent"
                    >
                      {s.agent_id.slice(0, 13)}…
                    </Link>
                  </td>
                  <td className="px-5 py-4">
                    <span className={statusBadge(s.status)}>{s.status}</span>
                  </td>
                  <td className="px-5 py-4">
                    <RiskBar score={s.memory_risk_score} />
                  </td>
                  <td className="px-5 py-4 font-mono tabular-nums">{s.turn_count}</td>
                  <td className="px-5 py-4 font-mono tabular-nums text-warden-muted">
                    {s.context_ref_count}
                  </td>
                  <td className="px-5 py-4 font-mono tabular-nums text-warden-muted">
                    {s.assertion_count}
                  </td>
                  <td className="px-5 py-4 text-xs text-warden-muted">
                    {formatDate(s.started_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
