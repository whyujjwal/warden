import Link from "next/link";
import { warden } from "@/lib/api";
import type { ApprovalSummary, AuditEvent, DashboardStats } from "@/lib/types";
import { LiveRuns } from "@/components/LiveRuns";
import { PageHeader } from "@/components/PageHeader";
import { StatCard } from "@/components/StatCard";
import { formatDate, statusBadge, truncateHash } from "@/lib/utils";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  let stats: DashboardStats | null = null;
  let approvals: ApprovalSummary[] = [];
  let events: AuditEvent[] = [];
  let health: { status: string; version: string } | null = null;
  let error: string | null = null;

  try {
    [stats, approvals, events, health] = await Promise.all([
      warden.dashboard(),
      warden.approvals("pending"),
      warden.auditEvents(8),
      warden.health(),
    ]);
  } catch (e) {
    error = e instanceof Error ? e.message : "Cannot reach Warden API";
    stats = null;
    approvals = [];
    events = [];
    health = null;
  }

  return (
    <>
      <PageHeader
        title="Control Tower"
        description={`Warden v${health?.version || "?"} — system of record for agent actions`}
        actions={
          <>
            <LiveRuns />
            <Link href="/simulate" className="btn-primary">
              Simulate Action
            </Link>
          </>
        }
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          API unreachable: {error}. Start the stack with <code className="font-mono">make up</code>.
        </div>
      )}

      {stats && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Pending Approvals"
              value={stats.pending_approvals}
              variant={stats.pending_approvals > 0 ? "warning" : "default"}
              delay={0}
            />
            <StatCard label="Registered Agents" value={stats.total_agents} delay={80} />
            <StatCard label="Total Actions" value={stats.total_actions} delay={160} />
            <StatCard
              label="Audit Chain"
              value={stats.chain_valid ? "VALID" : "BROKEN"}
              sub={`${stats.audit_events} events`}
              variant={stats.chain_valid ? "success" : "danger"}
              delay={240}
            />
          </div>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Avg Risk Score"
              value={stats.avg_risk_score.toFixed(3)}
              variant={
                stats.avg_risk_score >= 0.6
                  ? "danger"
                  : stats.avg_risk_score >= 0.3
                    ? "warning"
                    : "success"
              }
              delay={320}
            />
            <StatCard
              label="Rate-Limited Agents"
              value={stats.rate_limited_agents}
              variant={stats.rate_limited_agents > 0 ? "warning" : "default"}
              delay={400}
            />
            <StatCard
              label="Quarantined"
              value={stats.quarantined_count}
              variant={stats.quarantined_count > 0 ? "danger" : "default"}
              delay={480}
            />
            <StatCard
              label="Global Halt"
              value={stats.global_halt ? "ACTIVE" : "OFF"}
              variant={stats.global_halt ? "danger" : "success"}
              delay={560}
            />
          </div>
        </>
      )}

      {stats?.kill_switch_active && (
        <div className="mt-6 animate-pulse-slow rounded-lg border border-red-900/50 bg-red-950/20 px-4 py-3">
          <p className="font-mono text-sm text-warden-danger">
            ⚠ KILL SWITCH ACTIVE
            {stats.global_halt && " — Global halt"}
            {stats.quarantined_count > 0 && ` — ${stats.quarantined_count} agent(s) quarantined`}
          </p>
          <Link href="/killswitch" className="mt-1 inline-block text-xs text-red-300 underline">
            Manage kill switch →
          </Link>
        </div>
      )}

      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <section>
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
              Approval Inbox
            </h2>
            <Link href="/inbox" className="text-xs text-warden-accent hover:underline">
              View all →
            </Link>
          </div>
          {approvals.length === 0 ? (
            <div className="panel px-5 py-8 text-center text-sm text-warden-muted">
              No pending approvals
            </div>
          ) : (
            <div className="space-y-3">
              {approvals.slice(0, 3).map((a) => (
                <div key={a.id} className="panel px-4 py-3">
                  <div className="flex items-center justify-between">
                    <code className="font-mono text-sm text-warden-accent">{a.action_type}</code>
                    <span className={statusBadge(a.status)}>{a.status}</span>
                  </div>
                  <p className="mt-1 font-mono text-xs text-warden-muted">
                    Expires {formatDate(a.expires_at)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>

        <section>
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
              Recent Audit Events
            </h2>
            <Link href="/audit" className="text-xs text-warden-accent hover:underline">
              Explorer →
            </Link>
          </div>
          <div className="panel divide-y divide-warden-border">
            {events.length === 0 ? (
              <p className="px-4 py-8 text-center text-sm text-warden-muted">No events yet</p>
            ) : (
              events.map((e) => (
                <div key={e.id} className="flex items-center gap-4 px-4 py-3 text-sm">
                  <span className="font-mono text-xs text-warden-muted">#{e.seq}</span>
                  <span className="font-mono text-warden-info">{e.event_type}</span>
                  <span className="ml-auto font-mono text-xs text-warden-muted">
                    {truncateHash(e.hash)}
                  </span>
                  <span className="text-xs text-warden-muted">{formatDate(e.created_at)}</span>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </>
  );
}
