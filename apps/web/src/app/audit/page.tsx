import { warden } from "@/lib/api";
import type { AuditEvent } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { formatDate, truncateHash } from "@/lib/utils";

export const dynamic = "force-dynamic";

const EVENT_COLORS: Record<string, string> = {
  "action.proposed": "text-warden-info",
  "policy.evaluated": "text-warden-accent",
  "approval.requested": "text-amber-400",
  "approval.decided": "text-warden-success",
  "approval.expired": "text-warden-muted",
  "action.outcome": "text-emerald-400",
  "killswitch.triggered": "text-warden-danger",
  "killswitch.reset": "text-warden-muted",
};

export default async function AuditPage() {
  let events: AuditEvent[] = [];
  let verify = { valid: false, event_count: 0 };
  let error: string | null = null;

  try {
    [events, verify] = await Promise.all([warden.auditEvents(100), warden.verifyAudit()]);
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  return (
    <>
      <PageHeader
        title="Audit Ledger"
        description="Append-only, hash-chained system of record"
        actions={
          <div
            className={`rounded-md border px-3 py-1.5 font-mono text-xs ${
              verify.valid
                ? "border-emerald-800/40 bg-emerald-950/30 text-warden-success"
                : "border-red-800/40 bg-red-950/30 text-warden-danger"
            }`}
          >
            Chain {verify.valid ? "VALID" : "INVALID"} · {verify.event_count} events
          </div>
        }
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      <div className="space-y-3">
        {events.map((e, i) => (
          <div
            key={e.id}
            className="panel animate-slide-up p-4 opacity-0"
            style={{ animationDelay: `${Math.min(i * 30, 600)}ms`, animationFillMode: "forwards" }}
          >
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-mono text-xs text-warden-muted">#{e.seq}</span>
              <span className={`font-mono text-sm font-medium ${EVENT_COLORS[e.event_type] || "text-warden-text"}`}>
                {e.event_type}
              </span>
              {e.actor && (
                <span className="font-mono text-xs text-warden-muted">actor:{e.actor.slice(0, 20)}</span>
              )}
              <span className="ml-auto text-xs text-warden-muted">{formatDate(e.created_at)}</span>
            </div>

            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              <div className="rounded border border-warden-border bg-warden-bg p-2">
                <p className="text-[10px] uppercase tracking-widest text-warden-muted">prev_hash</p>
                <p className="font-mono text-xs break-all">{truncateHash(e.prev_hash, 24)}</p>
              </div>
              <div className="rounded border border-warden-border bg-warden-bg p-2">
                <p className="text-[10px] uppercase tracking-widest text-warden-muted">hash</p>
                <p className="font-mono text-xs break-all text-warden-accent">{truncateHash(e.hash, 24)}</p>
              </div>
            </div>

            <pre className="mt-3 overflow-x-auto rounded border border-warden-border bg-warden-bg p-2 font-mono text-[11px] leading-relaxed text-warden-muted">
              {JSON.stringify(e.payload_snapshot, null, 2)}
            </pre>
          </div>
        ))}
      </div>
    </>
  );
}
