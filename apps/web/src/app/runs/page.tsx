import Link from "next/link";
import { warden } from "@/lib/api";
import type { TaskRun } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { formatDate, statusBadge } from "@/lib/utils";

export const dynamic = "force-dynamic";

const STATUS_FILTERS = [
  { label: "All", value: "" },
  { label: "Queued", value: "queued" },
  { label: "Executing", value: "executing" },
  { label: "Waiting", value: "waiting_approval" },
  { label: "Completed", value: "completed" },
  { label: "Failed", value: "failed" },
];

export default async function RunsPage({
  searchParams,
}: {
  searchParams: Promise<{ status?: string; task_id?: string }>;
}) {
  const { status, task_id } = await searchParams;

  let runs: TaskRun[] = [];
  let error: string | null = null;

  try {
    runs = await warden.listRuns({
      status: status || undefined,
      task_id: task_id || undefined,
      limit: 50,
    });
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  const activeCount = runs.filter((r) =>
    ["queued", "executing", "waiting", "waiting_approval", "delayed"].includes(r.status),
  ).length;

  return (
    <>
      <PageHeader
        title="Task Runs"
        description="Live orchestrator run explorer — status, tags, and governance linkage"
        actions={
          <Link href="/tasks" className="btn-ghost">
            Task Registry →
          </Link>
        }
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      <div className="mb-6 flex flex-wrap gap-2">
        {STATUS_FILTERS.map((f) => {
          const params = new URLSearchParams();
          if (f.value) params.set("status", f.value);
          if (task_id) params.set("task_id", task_id);
          const href = params.toString() ? `/runs?${params}` : "/runs";
          const active = (status ?? "") === f.value;
          return (
            <Link
              key={f.label}
              href={href}
              className={
                active
                  ? "rounded-md border border-amber-900/30 bg-amber-950/30 px-3 py-1.5 font-mono text-xs text-warden-accent"
                  : "rounded-md border border-warden-border px-3 py-1.5 font-mono text-xs text-warden-muted hover:bg-warden-border/30"
              }
            >
              {f.label}
            </Link>
          );
        })}
      </div>

      {runs.length > 0 && (
        <div className="mb-6 grid gap-4 sm:grid-cols-3">
          <div className="panel p-5">
            <p className="text-xs uppercase tracking-widest text-warden-muted">Showing</p>
            <p className="mt-2 font-mono text-2xl">{runs.length}</p>
          </div>
          <div className="panel p-5">
            <p className="text-xs uppercase tracking-widest text-warden-muted">Active</p>
            <p className="mt-2 font-mono text-2xl text-warden-info">{activeCount}</p>
          </div>
          <div className="panel p-5">
            <p className="text-xs uppercase tracking-widest text-warden-muted">Filter</p>
            <p className="mt-2 font-mono text-sm">{status || "all statuses"}</p>
          </div>
        </div>
      )}

      {runs.length === 0 ? (
        <div className="panel px-6 py-16 text-center">
          <p className="font-mono text-warden-muted">No runs found</p>
          <p className="mt-2 text-sm text-warden-muted">
            Trigger a task from the{" "}
            <Link href="/tasks" className="text-warden-accent underline">
              Task Registry
            </Link>
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {runs.map((run, i) => (
            <Link
              key={run.id}
              href={`/runs/${run.id}`}
              className="panel block animate-slide-up p-5 opacity-0 transition-colors hover:border-warden-accent/40"
              style={{ animationDelay: `${i * 40}ms`, animationFillMode: "forwards" }}
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-3">
                  <span className={statusBadge(run.status)}>{run.status}</span>
                  <span className="font-mono text-sm text-warden-accent">{run.task_id}</span>
                  <span className="font-mono text-xs text-warden-muted">
                    {run.id.slice(0, 13)}…
                  </span>
                </div>
                <span className="text-xs text-warden-muted">{formatDate(run.created_at)}</span>
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-warden-muted">
                <span className="font-mono">
                  attempt {run.attempt}/{run.max_attempts}
                </span>
                <span className="font-mono">queue {run.queue_name}</span>
                {run.started_at && (
                  <span>started {formatDate(run.started_at)}</span>
                )}
              </div>
              {run.tags.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {run.tags.map((tag) => (
                    <span
                      key={tag}
                      className="rounded bg-warden-bg px-1.5 py-0.5 font-mono text-[10px] text-warden-muted"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              )}
            </Link>
          ))}
        </div>
      )}
    </>
  );
}
