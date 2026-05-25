"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import type { ApprovalSummary } from "@/lib/types";
import { warden } from "@/lib/api";
import { formatDate, statusBadge } from "@/lib/utils";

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

  return (
    <div className="panel overflow-hidden animate-slide-up opacity-0" style={{ animationFillMode: "forwards" }}>
      <div className="flex items-start justify-between border-b border-warden-border px-5 py-4">
        <div>
          <div className="flex items-center gap-2">
            <span className={statusBadge(approval.status)}>{approval.status}</span>
            <code className="font-mono text-sm text-warden-accent">{approval.action_type}</code>
          </div>
          <p className="mt-1 font-mono text-xs text-warden-muted">
            {approval.id.slice(0, 8)}… · role:{approval.assignee_role || "any"}
          </p>
        </div>
        <div className="text-right text-xs text-warden-muted">
          <p>Expires {formatDate(approval.expires_at)}</p>
          <p className="mt-0.5">Created {formatDate(approval.created_at)}</p>
        </div>
      </div>

      <div className="px-5 py-4">
        <pre className="overflow-x-auto rounded border border-warden-border bg-warden-bg p-3 font-mono text-xs leading-relaxed text-warden-text">
          {JSON.stringify(payload, null, 2)}
        </pre>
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
