import Link from "next/link";
import { warden } from "@/lib/api";
import type { QueueStatus } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { QueueControls } from "./QueuesClient";

export const dynamic = "force-dynamic";

export default async function QueuesPage() {
  let queues: QueueStatus[] = [];
  let error: string | null = null;

  try {
    queues = await warden.listQueues();
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  const totalDepth = queues.reduce((sum, q) => sum + q.depth, 0);
  const pausedCount = queues.filter((q) => q.paused).length;

  return (
    <>
      <PageHeader
        title="Run Queues"
        description="Redis-backed queue depth, concurrency limits, and pause/resume controls"
        actions={
          <Link href="/runs" className="btn-ghost">
            View Runs →
          </Link>
        }
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      <div className="mb-8 grid gap-4 sm:grid-cols-3">
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Queues</p>
          <p className="mt-2 font-mono text-2xl">{queues.length}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Total Depth</p>
          <p className="mt-2 font-mono text-2xl text-warden-info">{totalDepth}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Paused</p>
          <p className="mt-2 font-mono text-2xl">{pausedCount}</p>
        </div>
      </div>

      <QueueControls queues={queues} />
    </>
  );
}
