import Link from "next/link";
import { notFound } from "next/navigation";
import { warden } from "@/lib/api";
import { PageHeader } from "@/components/PageHeader";
import { formatDate, statusBadge } from "@/lib/utils";
import { TriggerTaskForm } from "./TaskDetailClient";

export const dynamic = "force-dynamic";

export default async function TaskDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  let task;
  try {
    task = await warden.getTask(id);
  } catch {
    notFound();
  }

  const queueName = (task.queue_config?.name as string | undefined) ?? "default";
  const maxAttempts =
    (task.retry_config?.max_attempts as number | undefined) ?? 3;
  const concurrency =
    (task.queue_config?.concurrency_limit as number | undefined) ?? 10;

  return (
    <>
      <PageHeader
        title={task.name}
        description={task.description || task.id}
        actions={
          <Link href="/tasks" className="btn-ghost">
            ← Tasks
          </Link>
        }
      />

      <div className="mb-8 grid gap-4 sm:grid-cols-4">
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Status</p>
          <div className="mt-2">
            <span className={statusBadge(task.active ? "active" : "expired")}>
              {task.active ? "active" : "inactive"}
            </span>
          </div>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Machine</p>
          <p className="mt-2 font-mono text-sm">{task.machine}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Queue</p>
          <p className="mt-2 font-mono text-sm">{queueName}</p>
          <p className="mt-1 text-xs text-warden-muted">concurrency {concurrency}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Retries</p>
          <p className="mt-2 font-mono text-2xl">{maxAttempts}</p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section>
          <h2 className="mb-4 font-mono text-sm uppercase tracking-widest text-warden-muted">
            Steps
          </h2>
          {task.steps.length === 0 ? (
            <div className="panel px-5 py-8 text-center text-sm text-warden-muted">
              No steps defined
            </div>
          ) : (
            <div className="space-y-3">
              {task.steps.map((step, i) => (
                <div key={i} className="panel p-4">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-warden-muted">#{i + 1}</span>
                    <code className="font-mono text-sm text-warden-accent">
                      {step.name ?? step.type ?? `step-${i}`}
                    </code>
                  </div>
                  <pre className="mt-2 overflow-x-auto rounded border border-warden-border bg-warden-bg p-2 font-mono text-[11px] text-warden-muted">
                    {JSON.stringify(step, null, 2)}
                  </pre>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="space-y-6">
          <TriggerTaskForm taskId={task.id} />

          <div className="panel p-5">
            <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
              Configuration
            </h2>
            <dl className="mt-4 space-y-3 text-sm">
              <div>
                <dt className="text-xs uppercase tracking-widest text-warden-muted">Handler</dt>
                <dd className="mt-1 font-mono">{task.handler_type}</dd>
              </div>
              {task.webhook_url && (
                <div>
                  <dt className="text-xs uppercase tracking-widest text-warden-muted">Webhook</dt>
                  <dd className="mt-1 break-all font-mono text-xs text-warden-info">
                    {task.webhook_url}
                  </dd>
                </div>
              )}
              {task.ttl_seconds != null && (
                <div>
                  <dt className="text-xs uppercase tracking-widest text-warden-muted">TTL</dt>
                  <dd className="mt-1 font-mono">{task.ttl_seconds}s</dd>
                </div>
              )}
              {task.max_duration_seconds != null && (
                <div>
                  <dt className="text-xs uppercase tracking-widest text-warden-muted">
                    Max Duration
                  </dt>
                  <dd className="mt-1 font-mono">{task.max_duration_seconds}s</dd>
                </div>
              )}
              <div>
                <dt className="text-xs uppercase tracking-widest text-warden-muted">Created</dt>
                <dd className="mt-1">{formatDate(task.created_at)}</dd>
              </div>
            </dl>
          </div>
        </section>
      </div>
    </>
  );
}
