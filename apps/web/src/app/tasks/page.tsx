import Link from "next/link";
import { warden } from "@/lib/api";
import type { TaskDefinition } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { formatDate, statusBadge } from "@/lib/utils";
import { TriggerTestButton } from "./TasksClient";

export const dynamic = "force-dynamic";

export default async function TasksPage() {
  let tasks: TaskDefinition[] = [];
  let error: string | null = null;

  try {
    tasks = await warden.listTasks();
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  const firstTask = tasks[0];

  return (
    <>
      <PageHeader
        title="Task Registry"
        description="Registered task definitions — steps, retry config, and queue routing"
        actions={firstTask ? <TriggerTestButton taskId={firstTask.id} /> : undefined}
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      {tasks.length === 0 ? (
        <div className="panel px-6 py-16 text-center">
          <p className="font-mono text-warden-muted">No tasks registered</p>
          <p className="mt-2 text-sm text-warden-muted">
            Register tasks via <code className="font-mono">POST /v1/tasks</code> or the SDK.
          </p>
        </div>
      ) : (
        <div className="panel overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-warden-border bg-warden-bg/50 text-left text-xs uppercase tracking-widest text-warden-muted">
                <th className="px-5 py-3">Task ID</th>
                <th className="px-5 py-3">Name</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Machine</th>
                <th className="px-5 py-3">Queue</th>
                <th className="px-5 py-3 text-right">Steps</th>
                <th className="px-5 py-3">Created</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-warden-border">
              {tasks.map((task) => {
                const queueName =
                  (task.queue_config?.name as string | undefined) ?? "default";
                return (
                  <tr key={task.id} className="hover:bg-warden-border/10">
                    <td className="px-5 py-4">
                      <Link
                        href={`/tasks/${task.id}`}
                        className="font-mono text-sm text-warden-accent hover:underline"
                      >
                        {task.id}
                      </Link>
                    </td>
                    <td className="px-5 py-4">
                      <p>{task.name}</p>
                      {task.description && (
                        <p className="mt-0.5 text-xs text-warden-muted line-clamp-1">
                          {task.description}
                        </p>
                      )}
                    </td>
                    <td className="px-5 py-4">
                      <span className={statusBadge(task.active ? "active" : "expired")}>
                        {task.active ? "active" : "inactive"}
                      </span>
                    </td>
                    <td className="px-5 py-4 font-mono text-xs text-warden-muted">
                      {task.machine}
                    </td>
                    <td className="px-5 py-4 font-mono text-xs text-warden-muted">
                      {queueName}
                    </td>
                    <td className="px-5 py-4 text-right font-mono tabular-nums text-warden-muted">
                      {task.steps.length}
                    </td>
                    <td className="px-5 py-4 text-xs text-warden-muted">
                      {formatDate(task.created_at)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
