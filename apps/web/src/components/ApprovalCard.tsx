"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ApprovalSummary } from "@/lib/types";
import { warden } from "@/lib/api";
import { formatDate, riskTier, statusBadge } from "@/lib/utils";
import { RiskBar } from "./RiskBar";

export function ApprovalCard({ approval }: { approval: ApprovalSummary }) {
  const router = useRouter();
  const [loading, setLoading] = useState<"approve" | "deny" | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function decide(approved: boolean) {
    setLoading(approved ? "approve" : "deny");
    setError(null);
    try {
      await warden.decideApproval(approval.id, approved);
      router.refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed");
    } finally {
      setLoading(null);
    }
  }

  const payload = approval.action_payload || {};
  const isPending = approval.status === "pending";
  const tier = riskTier(approval.risk_score);
  const borderAccent =
    tier === "critical"
      ? "border-red-900/60 shadow-danger"
      : tier === "high"
        ? "border-orange-900/40"
        : tier === "medium"
          ? "border-amber-900/40"
          : "border-warden-border";

  return (
    <div
      className={`panel overflow-hidden animate-slide-up opacity-0 ${borderAccent}`}
      style={{ animationFillMode: "forwards" }}
    >
      <div className="flex items-start justify-between border-b border-warden-border px-5 py-4">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className={statusBadge(approval.status)}>{approval.status}</span>
            <code className="font-mono text-sm text-warden-accent">{approval.action_type}</code>
            <span className="font-mono text-[10px] uppercase tracking-widest text-warden-muted">
              risk: {tier}
            </span>
          </div>
          <p className="mt-1 font-mono text-xs text-warden-muted">
            {approval.id.slice(0, 8)}… · role:{approval.assignee_role || "any"}
            {approval.callback_url && (
              <>
                {" "}
                · callback:
                <span className="ml-1 text-warden-info">
                  {approval.callback_status || "pending"}
                </span>
              </>
            )}
          </p>
          {approval.reasoning && (
            <p className="mt-2 text-sm italic text-warden-muted">
              “{approval.reasoning}”
            </p>
          )}
        </div>
        <div className="ml-4 flex flex-col items-end gap-2 text-right text-xs text-warden-muted">
          <RiskBar score={approval.risk_score} />
          <p>Expires {formatDate(approval.expires_at)}</p>
          <p className="opacity-70">Created {formatDate(approval.created_at)}</p>
        </div>
      </div>

      <div className="px-5 py-4">
        <pre className="overflow-x-auto rounded border border-warden-border bg-warden-bg p-3 font-mono text-xs leading-relaxed text-warden-text">
          {JSON.stringify(payload, null, 2)}
        </pre>
        <p className="mt-2 text-[10px]">
          <Link
            href={`/audit?action_id=${approval.action_id}`}
            className="font-mono text-warden-muted hover:text-warden-accent"
          >
            View audit chain →
          </Link>
        </p>
      </div>

      {isPending && (
        <div className="flex items-center gap-3 border-t border-warden-border bg-warden-bg/50 px-5 py-4">
          <button
            className="btn-primary flex-1"
            disabled={!!loading}
            onClick={() => decide(true)}
          >
            {loading === "approve" ? "Approving…" : "Approve"}
          </button>
          <button
            className="btn-danger flex-1"
            disabled={!!loading}
            onClick={() => decide(false)}
          >
            {loading === "deny" ? "Denying…" : "Deny"}
          </button>
        </div>
      )}

      {error && (
        <p className="border-t border-red-900/30 bg-red-950/20 px-5 py-2 text-xs text-warden-danger">
          {error}
        </p>
      )}
    </div>
  );
}
