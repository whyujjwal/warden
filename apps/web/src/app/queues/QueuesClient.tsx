"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { warden } from "@/lib/api";
import type { QueueStatus } from "@/lib/types";
import { statusBadge } from "@/lib/utils";

export function QueueControls({ queues }: { queues: QueueStatus[] }) {
  const router = useRouter();
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function togglePause(queue: QueueStatus) {
    setLoading(queue.name);
    setError(null);
    try {
      if (queue.paused) {
        await warden.resumeQueue(queue.name);
      } else {
        await warden.pauseQueue(queue.name);
      }
      router.refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Queue action failed");
    } finally {
      setLoading(null);
    }
  }

  if (queues.length === 0) {
    return (
      <div className="panel px-6 py-12 text-center">
        <p className="font-mono text-warden-muted">No queues configured</p>
      </div>
    );
  }

  return (
    <>
      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {queues.map((q) => (
          <div key={q.name} className="panel p-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-mono text-lg text-warden-accent">{q.name}</p>
                <span className={statusBadge(q.paused ? "expired" : "active")}>
                  {q.paused ? "paused" : "running"}
                </span>
              </div>
              <button
                className={q.paused ? "btn-primary" : "btn-ghost"}
                disabled={loading !== null}
                onClick={() => togglePause(q)}
              >
                {loading === q.name
                  ? "…"
                  : q.paused
                    ? "Resume"
                    : "Pause"}
              </button>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-3">
              <div className="rounded border border-warden-border bg-warden-bg px-3 py-2">
                <p className="text-[10px] uppercase tracking-widest text-warden-muted">Depth</p>
                <p className="font-mono text-xl">{q.depth}</p>
              </div>
              <div className="rounded border border-warden-border bg-warden-bg px-3 py-2">
                <p className="text-[10px] uppercase tracking-widest text-warden-muted">Active</p>
                <p className="font-mono text-xl">{q.active_runs}</p>
              </div>
              <div className="rounded border border-warden-border bg-warden-bg px-3 py-2">
                <p className="text-[10px] uppercase tracking-widest text-warden-muted">Queued</p>
                <p className="font-mono text-xl">{q.queued_runs}</p>
              </div>
              <div className="rounded border border-warden-border bg-warden-bg px-3 py-2">
                <p className="text-[10px] uppercase tracking-widest text-warden-muted">Limit</p>
                <p className="font-mono text-xl">{q.concurrency_limit}</p>
              </div>
            </div>
          </div>
        ))}
      </div>
    </>
  );
}
