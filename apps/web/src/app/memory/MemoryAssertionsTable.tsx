"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import Link from "next/link";
import { warden } from "@/lib/api";
import type { AssertionSummary } from "@/lib/types";
import { RiskBar } from "@/components/RiskBar";
import { cn, formatDate, statusBadge, truncateHash } from "@/lib/utils";

function verificationBadge(verification: string) {
  const base =
    "inline-flex items-center rounded px-2 py-0.5 text-xs font-mono uppercase tracking-wider";
  switch (verification) {
    case "cross":
      return cn(base, "bg-emerald-950/60 text-warden-success border border-emerald-800/40");
    case "single":
      return cn(base, "bg-sky-950/60 text-warden-info border border-sky-800/40");
    case "disputed":
      return cn(base, "bg-red-950/60 text-warden-danger border border-red-800/40");
    case "unverified":
    default:
      return cn(base, "bg-slate-900/60 text-warden-muted border border-warden-border");
  }
}

function VerifyAssertionRow({
  assertion,
  onVerified,
}: {
  assertion: AssertionSummary;
  onVerified: () => void | Promise<void>;
}) {
  const [verifier, setVerifier] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function verify() {
    if (!verifier.trim()) return;
    setLoading(true);
    setError(null);
    try {
      await warden.verifyAssertion(assertion.id, verifier.trim());
      onVerified();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Verify failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <tr className="hover:bg-warden-border/10">
      <td className="max-w-xs px-5 py-4">
        <p className="truncate text-sm" title={assertion.claim}>
          {assertion.claim}
        </p>
        <p className="mt-0.5 font-mono text-[10px] text-warden-muted">
          {truncateHash(assertion.claim_hash, 16)}
        </p>
      </td>
      <td className="px-5 py-4 font-mono text-xs text-warden-muted">{assertion.domain ?? "—"}</td>
      <td className="px-5 py-4">
        <RiskBar score={assertion.trust_score} />
      </td>
      <td className="px-5 py-4 font-mono tabular-nums text-warden-muted">
        {assertion.confidence.toFixed(2)}
      </td>
      <td className="px-5 py-4">
        <span className={verificationBadge(assertion.verification)}>{assertion.verification}</span>
        {assertion.verified_by.length > 0 && (
          <p className="mt-1 font-mono text-[10px] text-warden-muted">
            by {assertion.verified_by.join(", ")}
          </p>
        )}
      </td>
      <td className="px-5 py-4 font-mono text-xs uppercase text-warden-muted">
        {assertion.decay_class}
      </td>
      <td className="px-5 py-4">
        {assertion.policy_decision ? (
          <span className={statusBadge(assertion.policy_decision)}>{assertion.policy_decision}</span>
        ) : (
          <span className="text-warden-muted">—</span>
        )}
      </td>
      <td className="px-5 py-4">
        <Link
          href={`/agents/${assertion.agent_id}`}
          className="font-mono text-xs text-warden-muted hover:text-warden-accent"
        >
          {assertion.agent_id.slice(0, 13)}…
        </Link>
      </td>
      <td className="px-5 py-4 text-xs text-warden-muted">
        {formatDate(assertion.created_at)}
        {assertion.last_verified_at && (
          <p className="mt-0.5 text-[10px]">verified {formatDate(assertion.last_verified_at)}</p>
        )}
      </td>
      <td className="px-5 py-4">
        <div className="flex min-w-[180px] flex-col gap-1">
          <div className="flex gap-1">
            <input
              className="input py-1 text-xs"
              placeholder="verifier"
              value={verifier}
              onChange={(e) => setVerifier(e.target.value)}
              disabled={loading}
            />
            <button
              className="btn-ghost shrink-0 px-2 py-1 text-xs"
              disabled={loading || !verifier.trim()}
              onClick={verify}
            >
              Verify
            </button>
          </div>
          {error && <p className="text-[10px] text-warden-danger">{error}</p>}
        </div>
      </td>
    </tr>
  );
}

export function MemoryAssertionsTable({
  initialAssertions,
}: {
  initialAssertions: AssertionSummary[];
}) {
  const router = useRouter();
  const [assertions, setAssertions] = useState(initialAssertions);
  const [consolidating, setConsolidating] = useState(false);
  const [consolidateResult, setConsolidateResult] = useState<string | null>(null);
  const [consolidateError, setConsolidateError] = useState<string | null>(null);

  const agentIds = [...new Set(assertions.map((a) => a.agent_id))];

  async function consolidate(agentId: string) {
    setConsolidating(true);
    setConsolidateError(null);
    setConsolidateResult(null);
    try {
      const result = await warden.consolidateAssertions(agentId);
      setConsolidateResult(
        `Merged ${result.duplicates_merged} duplicates · ${result.unique_claims} unique claims`
      );
      router.refresh();
      const updated = await warden.listAssertions(undefined, undefined, 100);
      setAssertions(updated);
    } catch (e) {
      setConsolidateError(e instanceof Error ? e.message : "Consolidate failed");
    } finally {
      setConsolidating(false);
    }
  }

  return (
    <>
      {agentIds.length > 0 && (
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <span className="font-mono text-xs uppercase tracking-widest text-warden-muted">
            Consolidate duplicates
          </span>
          {agentIds.map((agentId) => (
            <button
              key={agentId}
              className="btn-ghost text-xs"
              disabled={consolidating}
              onClick={() => consolidate(agentId)}
            >
              {agentId.slice(0, 13)}…
            </button>
          ))}
          {consolidateResult && (
            <span className="text-xs text-warden-success">{consolidateResult}</span>
          )}
          {consolidateError && (
            <span className="text-xs text-warden-danger">{consolidateError}</span>
          )}
        </div>
      )}

      <div className="panel overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-warden-border bg-warden-bg/50 text-left text-xs uppercase tracking-widest text-warden-muted">
              <th className="px-5 py-3">Claim</th>
              <th className="px-5 py-3">Domain</th>
              <th className="px-5 py-3">Trust</th>
              <th className="px-5 py-3">Confidence</th>
              <th className="px-5 py-3">Verification</th>
              <th className="px-5 py-3">Decay</th>
              <th className="px-5 py-3">Policy</th>
              <th className="px-5 py-3">Agent</th>
              <th className="px-5 py-3">Created</th>
              <th className="px-5 py-3">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-warden-border">
            {assertions.map((a) => (
              <VerifyAssertionRow
                key={a.id}
                assertion={a}
                onVerified={async () => {
                  const updated = await warden.listAssertions(undefined, undefined, 100);
                  setAssertions(updated);
                }}
              />
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
