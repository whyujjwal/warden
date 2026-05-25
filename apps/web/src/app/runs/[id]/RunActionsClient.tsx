"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { warden } from "@/lib/api";

export function RunActions({ runId, status }: { runId: string; status: string }) {
  const router = useRouter();
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const terminal = ["completed", "canceled", "failed", "timed_out", "crashed", "expired"].includes(
    status,
  );

  async function cancel() {
    setLoading("cancel");
    setError(null);
    try {
      await warden.cancelRun(runId);
      router.refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Cancel failed");
    } finally {
      setLoading(null);
    }
  }

  async function replay() {
    setLoading("replay");
    setError(null);
    try {
      const run = await warden.replayRun(runId);
      router.push(`/runs/${run.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Replay failed");
    } finally {
      setLoading(null);
    }
  }

  return (
    <div>
      <div className="flex gap-2">
        {!terminal && (
          <button
            className="btn-danger"
            disabled={loading !== null}
            onClick={cancel}
          >
            {loading === "cancel" ? "Canceling…" : "Cancel Run"}
          </button>
        )}
        <button className="btn-ghost" disabled={loading !== null} onClick={replay}>
          {loading === "replay" ? "Replaying…" : "Replay Run"}
        </button>
      </div>
      {error && <p className="mt-2 text-xs text-warden-danger">{error}</p>}
    </div>
  );
}
