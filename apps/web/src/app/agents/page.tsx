import Link from "next/link";
import { warden } from "@/lib/api";
import type { AgentSummary } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { formatDate, statusBadge } from "@/lib/utils";

export const dynamic = "force-dynamic";

export default async function AgentsPage() {
  let agents: AgentSummary[] = [];
  let error: string | null = null;
  try {
    agents = await warden.agents();
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  return (
    <>
      <PageHeader
        title="Agent Fleet"
        description="Persistent identities for every agent in your fleet"
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      <div className="panel overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-warden-border bg-warden-bg/50 text-left text-xs uppercase tracking-widest text-warden-muted">
              <th className="px-5 py-3">Agent</th>
              <th className="px-5 py-3">Environment</th>
              <th className="px-5 py-3">Status</th>
              <th className="px-5 py-3">Actions</th>
              <th className="px-5 py-3">Rate Limit</th>
              <th className="px-5 py-3">Created</th>
              <th className="px-5 py-3"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-warden-border">
            {agents.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-5 py-12 text-center text-warden-muted">
                  No agents registered yet
                </td>
              </tr>
            ) : (
              agents.map((agent) => {
                const count = agent.rate_limit_count ?? 0;
                const limit = agent.rate_limit_limit ?? 60;
                const pct = limit > 0 ? Math.min(100, (count / limit) * 100) : 0;
                const color =
                  pct >= 90 ? "bg-warden-danger" : pct >= 70 ? "bg-warden-accent" : "bg-emerald-500";
                return (
                  <tr key={agent.id} className="hover:bg-warden-border/10">
                    <td className="px-5 py-4">
                      <Link href={`/agents/${agent.id}`} className="hover:text-warden-accent">
                        <p className="font-medium">{agent.name}</p>
                        <p className="font-mono text-xs text-warden-muted">
                          {agent.id.slice(0, 13)}…
                        </p>
                      </Link>
                    </td>
                    <td className="px-5 py-4 font-mono text-xs uppercase">
                      {agent.environment}
                    </td>
                    <td className="px-5 py-4">
                      <span className={statusBadge(agent.status)}>{agent.status}</span>
                    </td>
                    <td className="px-5 py-4 font-mono tabular-nums">{agent.action_count}</td>
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-20 overflow-hidden rounded-full bg-warden-border">
                          <div className={`h-full ${color}`} style={{ width: `${pct}%` }} />
                        </div>
                        <span className="font-mono text-xs tabular-nums text-warden-muted">
                          {count}/{limit}
                        </span>
                      </div>
                    </td>
                    <td className="px-5 py-4 text-xs text-warden-muted">
                      {formatDate(agent.created_at)}
                    </td>
                    <td className="px-5 py-4 text-right">
                      <Link
                        href={`/killswitch?agent=${agent.id}`}
                        className="text-xs text-warden-danger hover:underline"
                      >
                        Quarantine
                      </Link>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
