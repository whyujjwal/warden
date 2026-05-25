"use client";

import { useState } from "react";
import Link from "next/link";
import { warden } from "@/lib/api";
import type { ActionResponse } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { RiskBar } from "@/components/RiskBar";
import { statusBadge } from "@/lib/utils";

const PRESETS = [
  {
    label: "High-value payment ($5k)",
    type: "payment.send",
    payload: { amount: 5000, currency: "USD", to: "vendor@acme.com" },
  },
  {
    label: "Small payment ($50)",
    type: "payment.send",
    payload: { amount: 50, currency: "USD", to: "test@example.com" },
  },
  {
    label: "Database delete",
    type: "db.delete",
    payload: { table: "users" },
  },
  {
    label: "Bulk email",
    type: "email.send",
    payload: { audience: 10, subject: "Newsletter" },
  },
];

const DEMO_AGENT = "550e8400-e29b-41d4-a716-446655440000";

export default function SimulatePage() {
  const [result, setResult] = useState<ActionResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function simulate(type: string, payload: Record<string, unknown>) {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await warden.requestAction({
        agent_id: DEMO_AGENT,
        type,
        payload,
      });
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Simulate Agent Action"
        description="Test the policy gate end-to-end — the 60-second demo"
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="panel p-6">
          <h2 className="font-mono text-xs uppercase tracking-widest text-warden-muted">
            Presets
          </h2>
          <div className="mt-4 space-y-2">
            {PRESETS.map((p) => (
              <button
                key={p.label}
                className="btn-ghost w-full justify-start text-left"
                disabled={loading}
                onClick={() => simulate(p.type, p.payload)}
              >
                <span className="font-mono text-warden-accent">{p.type}</span>
                <span className="ml-2 text-warden-muted">— {p.label}</span>
              </button>
            ))}
          </div>
          <p className="mt-4 font-mono text-xs text-warden-muted">
            Agent: {DEMO_AGENT.slice(0, 13)}…
          </p>
        </section>

        <section className="panel p-6">
          <h2 className="font-mono text-xs uppercase tracking-widest text-warden-muted">
            Result
          </h2>

          {loading && <p className="mt-4 text-sm text-warden-muted">Evaluating policy…</p>}

          {error && (
            <div className="mt-4 rounded border border-red-900/40 bg-red-950/20 p-3 text-sm text-warden-danger">
              {error}
            </div>
          )}

          {result && (
            <div className="mt-4 space-y-4">
              <div className="flex flex-wrap items-center gap-3">
                <span className={statusBadge(result.decision)}>{result.decision}</span>
                {result.risk_tier && (
                  <span className="font-mono text-[10px] uppercase tracking-widest text-warden-muted">
                    risk: {result.risk_tier}
                  </span>
                )}
                <RiskBar score={result.risk_score} />
              </div>
              <p className="text-sm text-warden-muted">{result.message}</p>
              {result.idempotent_replay && (
                <p className="text-xs text-warden-info">↺ Idempotent replay — original decision returned</p>
              )}
              {typeof result.rate_limit_remaining === "number" && (
                <p className="font-mono text-xs text-warden-muted">
                  Rate limit remaining: {result.rate_limit_remaining}
                </p>
              )}
              <pre className="overflow-x-auto rounded border border-warden-border bg-warden-bg p-3 font-mono text-xs">
                {JSON.stringify(result, null, 2)}
              </pre>

              <div className="flex gap-2">
                {result.decision === "require_approval" && result.approval_id && (
                  <Link href="/inbox" className="btn-primary inline-flex">
                    Go to Inbox →
                  </Link>
                )}
                {result.trace_id && (
                  <Link href={`/traces/${result.trace_id}`} className="btn-ghost inline-flex">
                    View Trace
                  </Link>
                )}
              </div>
            </div>
          )}
        </section>
      </div>
    </>
  );
}
