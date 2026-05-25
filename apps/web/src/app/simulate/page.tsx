"use client";

import { useState } from "react";
import Link from "next/link";
import { warden } from "@/lib/api";
import type {
  ActionResponse,
  EvaluateRetrievalResponse,
  MemoryWriteResponse,
  RegisterContextResponse,
} from "@/lib/types";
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

const MEMORY_PRESETS = [
  {
    label: "PII context (MEM-002)",
    description: "Register restricted context with SSN/financial labels",
    kind: "pii_context" as const,
  },
  {
    label: "Unverified assertion (MEM-001)",
    description: "Memory write requiring approval",
    kind: "unverified_assertion" as const,
  },
  {
    label: "Low-trust retrieval (MEM-004)",
    description: "Pre-check retrieval with low-trust PII candidate",
    kind: "low_trust_retrieval" as const,
  },
];

const DEMO_AGENT = "550e8400-e29b-41d4-a716-446655440000";
const DEMO_SESSION = "demo-simulate-session";

type SimResult =
  | ActionResponse
  | RegisterContextResponse
  | MemoryWriteResponse
  | EvaluateRetrievalResponse;

function resultDecision(result: SimResult): string | null {
  if ("decision" in result && typeof result.decision === "string") return result.decision;
  if ("recommendation" in result) return result.recommendation;
  return null;
}

function resultRisk(result: SimResult): number | null | undefined {
  if ("risk_score" in result) return result.risk_score;
  if ("aggregate_risk" in result) return result.aggregate_risk;
  if ("memory_risk_score" in result) return result.memory_risk_score;
  return null;
}

export default function SimulatePage() {
  const [result, setResult] = useState<SimResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastKind, setLastKind] = useState<string>("action");

  async function simulate(type: string, payload: Record<string, unknown>) {
    setLoading(true);
    setError(null);
    setResult(null);
    setLastKind("action");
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

  async function simulateMemory(kind: (typeof MEMORY_PRESETS)[number]["kind"]) {
    setLoading(true);
    setError(null);
    setResult(null);
    setLastKind(kind);
    try {
      switch (kind) {
        case "pii_context": {
          const res = await warden.registerContext({
            agent_id: DEMO_AGENT,
            session_id: DEMO_SESSION,
            content: "User shared SSN and bank account for invoice",
            pii_labels: ["ssn", "financial"],
            sensitivity: "restricted",
            turn_index: 5,
          });
          setResult(res);
          break;
        }
        case "unverified_assertion": {
          const res = await warden.requestMemoryWrite({
            agent_id: DEMO_AGENT,
            write_type: "assertion",
            session_id: DEMO_SESSION,
            payload: {
              claim: "Simulate: vendor prefers NET-90 terms",
              domain: "billing",
              verification: "unverified",
              confidence: 0.7,
            },
          });
          setResult(res);
          break;
        }
        case "low_trust_retrieval": {
          const res = await warden.evaluateRetrieval({
            agent_id: DEMO_AGENT,
            query: "vendor payment terms",
            candidates: [
              {
                trust_score: 0.15,
                pii_labels: ["ssn"],
                sensitivity: "confidential",
              },
            ],
          });
          setResult(res);
          break;
        }
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setLoading(false);
    }
  }

  const decision = result ? resultDecision(result) : null;
  const risk = result ? resultRisk(result) : null;

  return (
    <>
      <PageHeader
        title="Simulate Agent Action"
        description="Test the policy gate end-to-end — the 60-second demo"
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-6">
          <section className="panel p-6">
            <h2 className="font-mono text-xs uppercase tracking-widest text-warden-muted">
              Action Presets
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
          </section>

          <section className="panel p-6">
            <h2 className="font-mono text-xs uppercase tracking-widest text-warden-muted">
              Memory Governance Presets
            </h2>
            <p className="mt-2 text-xs text-warden-muted">
              TrustAgent benchmark scenarios — PII context, unverified assertions, retrieval checks
            </p>
            <div className="mt-4 space-y-2">
              {MEMORY_PRESETS.map((p) => (
                <button
                  key={p.kind}
                  className="btn-ghost w-full justify-start text-left"
                  disabled={loading}
                  onClick={() => simulateMemory(p.kind)}
                >
                  <span className="font-mono text-warden-accent">{p.label}</span>
                  <span className="ml-2 text-warden-muted">— {p.description}</span>
                </button>
              ))}
            </div>
          </section>

          <p className="font-mono text-xs text-warden-muted">
            Agent: {DEMO_AGENT.slice(0, 13)}… · Session: {DEMO_SESSION}
          </p>
        </div>

        <section className="panel p-6">
          <h2 className="font-mono text-xs uppercase tracking-widest text-warden-muted">
            Result
          </h2>

          {loading && <p className="mt-4 text-sm text-warden-muted">Evaluating…</p>}

          {error && (
            <div className="mt-4 rounded border border-red-900/40 bg-red-950/20 p-3 text-sm text-warden-danger">
              {error}
            </div>
          )}

          {result && (
            <div className="mt-4 space-y-4">
              <p className="font-mono text-[10px] uppercase tracking-widest text-warden-muted">
                {lastKind.replace(/_/g, " ")}
              </p>
              {decision && (
                <div className="flex flex-wrap items-center gap-3">
                  <span className={statusBadge(decision)}>{decision}</span>
                  {"risk_tier" in result && result.risk_tier && (
                    <span className="font-mono text-[10px] uppercase tracking-widest text-warden-muted">
                      risk: {result.risk_tier}
                    </span>
                  )}
                  <RiskBar score={risk} />
                </div>
              )}
              {"message" in result && result.message && (
                <p className="text-sm text-warden-muted">{result.message}</p>
              )}
              {"blocked_count" in result && (
                <p className="font-mono text-xs text-warden-muted">
                  Blocked: {result.blocked_count} · Approval required:{" "}
                  {result.approval_required_count}
                </p>
              )}
              {"idempotent_replay" in result && result.idempotent_replay && (
                <p className="text-xs text-warden-info">
                  ↺ Idempotent replay — original decision returned
                </p>
              )}
              {"rate_limit_remaining" in result &&
                typeof result.rate_limit_remaining === "number" && (
                  <p className="font-mono text-xs text-warden-muted">
                    Rate limit remaining: {result.rate_limit_remaining}
                  </p>
                )}
              <pre className="overflow-x-auto rounded border border-warden-border bg-warden-bg p-3 font-mono text-xs">
                {JSON.stringify(result, null, 2)}
              </pre>

              <div className="flex flex-wrap gap-2">
                {"decision" in result &&
                  result.decision === "require_approval" &&
                  "approval_id" in result &&
                  result.approval_id && (
                    <Link href="/inbox" className="btn-primary inline-flex">
                      Go to Inbox →
                    </Link>
                  )}
                {"trace_id" in result && result.trace_id && (
                  <Link href={`/traces/${result.trace_id}`} className="btn-ghost inline-flex">
                    View Trace
                  </Link>
                )}
                {lastKind === "pii_context" && (
                  <Link href={`/sessions/${DEMO_SESSION}`} className="btn-ghost inline-flex">
                    View Session
                  </Link>
                )}
                {lastKind === "unverified_assertion" && (
                  <Link href="/memory" className="btn-ghost inline-flex">
                    View Memory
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
