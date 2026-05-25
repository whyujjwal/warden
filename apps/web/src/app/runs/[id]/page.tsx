import Link from "next/link";
import { notFound } from "next/navigation";
import { warden } from "@/lib/api";
import { PageHeader } from "@/components/PageHeader";
import { formatDate, statusBadge } from "@/lib/utils";
import { RunActions } from "./RunActionsClient";

export const dynamic = "force-dynamic";

export default async function RunDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  let run;
  try {
    run = await warden.getRun(id);
  } catch {
    notFound();
  }

  const steps = run.steps ?? [];

  return (
    <>
      <PageHeader
        title="Run Timeline"
        description={`${run.task_id} · ${run.id.slice(0, 16)}…`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link href="/runs" className="btn-ghost">
              ← Runs
            </Link>
            <RunActions runId={run.id} status={run.status} />
          </div>
        }
      />

      <div className="mb-8 grid gap-4 sm:grid-cols-4">
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Status</p>
          <div className="mt-2">
            <span className={statusBadge(run.status)}>{run.status}</span>
          </div>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Attempt</p>
          <p className="mt-2 font-mono text-2xl">
            {run.attempt}/{run.max_attempts}
          </p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Queue</p>
          <p className="mt-2 font-mono text-sm">{run.queue_name}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Duration</p>
          <p className="mt-2 text-sm">
            {formatDate(run.started_at)}
            <br />
            <span className="text-warden-muted">→ {formatDate(run.finished_at)}</span>
          </p>
        </div>
      </div>

      {run.error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {run.error}
        </div>
      )}

      {run.tags.length > 0 && (
        <div className="mb-6 flex flex-wrap gap-1.5">
          {run.tags.map((tag) => (
            <span
              key={tag}
              className="rounded bg-warden-bg px-2 py-1 font-mono text-xs text-warden-muted"
            >
              {tag}
            </span>
          ))}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <section className="lg:col-span-2">
          <h2 className="mb-4 font-mono text-sm uppercase tracking-widest text-warden-muted">
            Step Timeline
          </h2>
          {steps.length === 0 ? (
            <div className="panel px-5 py-8 text-center text-sm text-warden-muted">
              No step records yet
            </div>
          ) : (
            <div className="relative space-y-4 pl-6">
              <div className="absolute left-2 top-2 bottom-2 w-px bg-warden-border" />
              {steps.map((step, i) => (
                <div key={step.id} className="panel relative p-5">
                  <span className="absolute -left-[1.4rem] top-7 h-3 w-3 rounded-full border-2 border-warden-bg bg-warden-info" />
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs text-warden-muted">#{step.step_index + 1}</span>
                        <code className="font-mono text-sm text-warden-accent">
                          {step.step_name || `step-${step.step_index}`}
                        </code>
                        <span className={statusBadge(step.status)}>{step.status}</span>
                      </div>
                      {step.error && (
                        <p className="mt-2 text-sm text-warden-danger">{step.error}</p>
                      )}
                    </div>
                  </div>

                  {(step.action_id || step.approval_id) && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {step.action_id && (
                        <Link
                          href={`/audit?action_id=${step.action_id}`}
                          className="rounded border border-warden-border bg-warden-bg px-2 py-1 font-mono text-[10px] text-warden-info hover:border-warden-accent/40"
                        >
                          action {step.action_id.slice(0, 8)}…
                        </Link>
                      )}
                      {step.approval_id && (
                        <Link
                          href="/inbox"
                          className="rounded border border-amber-900/30 bg-amber-950/20 px-2 py-1 font-mono text-[10px] text-warden-accent hover:border-warden-accent/40"
                        >
                          approval {step.approval_id.slice(0, 8)}…
                        </Link>
                      )}
                    </div>
                  )}

                  {step.input && Object.keys(step.input).length > 0 && (
                    <pre className="mt-3 overflow-x-auto rounded border border-warden-border bg-warden-bg p-2 font-mono text-[11px] text-warden-muted">
                      {JSON.stringify(step.input, null, 2)}
                    </pre>
                  )}
                  {step.output != null && (
                    <pre className="mt-2 overflow-x-auto rounded border border-emerald-900/30 bg-emerald-950/10 p-2 font-mono text-[11px] text-warden-muted">
                      {JSON.stringify(step.output, null, 2)}
                    </pre>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="panel mt-6 p-5">
            <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
              Logs
            </h2>
            <p className="mt-3 font-mono text-xs text-warden-muted">
              Structured run logs will appear here when the worker streams output.
            </p>
            <div className="mt-4 rounded border border-dashed border-warden-border bg-warden-bg/50 px-4 py-8 text-center">
              <p className="font-mono text-[10px] uppercase tracking-widest text-warden-muted">
                Log stream placeholder
              </p>
            </div>
          </div>
        </section>

        <section className="space-y-4">
          <div className="panel p-5">
            <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
              Metadata
            </h2>
            <pre className="mt-3 overflow-x-auto rounded border border-warden-border bg-warden-bg p-2 font-mono text-[11px] text-warden-muted">
              {JSON.stringify(run.metadata ?? {}, null, 2)}
            </pre>
          </div>

          <div className="panel p-5">
            <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
              Payload
            </h2>
            <pre className="mt-3 overflow-x-auto rounded border border-warden-border bg-warden-bg p-2 font-mono text-[11px] text-warden-muted">
              {JSON.stringify(run.payload ?? {}, null, 2)}
            </pre>
          </div>

          {run.output != null && (
            <div className="panel p-5">
              <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
                Output
              </h2>
              <pre className="mt-3 overflow-x-auto rounded border border-warden-border bg-warden-bg p-2 font-mono text-[11px] text-warden-muted">
                {JSON.stringify(run.output, null, 2)}
              </pre>
            </div>
          )}

          {run.checkpoint && (
            <div className="panel p-5">
              <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
                Checkpoint
              </h2>
              <pre className="mt-3 overflow-x-auto rounded border border-amber-900/30 bg-amber-950/10 p-2 font-mono text-[11px] text-warden-muted">
                {JSON.stringify(run.checkpoint, null, 2)}
              </pre>
            </div>
          )}

          <div className="panel p-5 text-sm">
            <dl className="space-y-2">
              {run.trace_id && (
                <div>
                  <dt className="text-xs uppercase tracking-widest text-warden-muted">Trace</dt>
                  <dd className="mt-1">
                    <Link href={`/traces/${run.trace_id}`} className="font-mono text-warden-info hover:underline">
                      {run.trace_id.slice(0, 16)}…
                    </Link>
                  </dd>
                </div>
              )}
              {run.agent_id && (
                <div>
                  <dt className="text-xs uppercase tracking-widest text-warden-muted">Agent</dt>
                  <dd className="mt-1">
                    <Link href={`/agents/${run.agent_id}`} className="font-mono text-warden-accent hover:underline">
                      {run.agent_id.slice(0, 13)}…
                    </Link>
                  </dd>
                </div>
              )}
              <div>
                <dt className="text-xs uppercase tracking-widest text-warden-muted">Task</dt>
                <dd className="mt-1">
                  <Link href={`/tasks/${run.task_id}`} className="font-mono text-warden-accent hover:underline">
                    {run.task_id}
                  </Link>
                </dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-widest text-warden-muted">Created</dt>
                <dd className="mt-1">{formatDate(run.created_at)}</dd>
              </div>
            </dl>
          </div>
        </section>
      </div>
    </>
  );
}
