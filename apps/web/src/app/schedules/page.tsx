import Link from "next/link";
import { warden } from "@/lib/api";
import type { Schedule, TaskDefinition } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { formatDate, statusBadge } from "@/lib/utils";
import { CreateScheduleForm } from "./SchedulesClient";

export const dynamic = "force-dynamic";

export default async function SchedulesPage() {
  let schedules: Schedule[] = [];
  let tasks: TaskDefinition[] = [];
  let error: string | null = null;

  try {
    [schedules, tasks] = await Promise.all([warden.listSchedules(), warden.listTasks()]);
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  const activeCount = schedules.filter((s) => s.active).length;

  return (
    <>
      <PageHeader
        title="Cron Schedules"
        description="Recurring task triggers with deduplication and payload templates"
        actions={
          <Link href="/tasks" className="btn-ghost">
            Tasks →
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
          <p className="text-xs uppercase tracking-widest text-warden-muted">Total</p>
          <p className="mt-2 font-mono text-2xl">{schedules.length}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Active</p>
          <p className="mt-2 font-mono text-2xl text-warden-success">{activeCount}</p>
        </div>
        <div className="panel p-5">
          <p className="text-xs uppercase tracking-widest text-warden-muted">Tasks</p>
          <p className="mt-2 font-mono text-2xl">{tasks.length}</p>
        </div>
      </div>

      <div className="mb-8">
        <CreateScheduleForm tasks={tasks} />
      </div>

      <section>
        <h2 className="mb-4 font-mono text-sm uppercase tracking-widest text-warden-muted">
          Registered Schedules
        </h2>
        {schedules.length === 0 ? (
          <div className="panel px-6 py-12 text-center">
            <p className="font-mono text-warden-muted">No schedules yet</p>
            <p className="mt-2 text-sm text-warden-muted">
              Create a cron schedule above to trigger tasks on a recurring basis.
            </p>
          </div>
        ) : (
          <div className="panel overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-warden-border bg-warden-bg/50 text-left text-xs uppercase tracking-widest text-warden-muted">
                  <th className="px-5 py-3">Task</th>
                  <th className="px-5 py-3">Cron</th>
                  <th className="px-5 py-3">Timezone</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">Next Run</th>
                  <th className="px-5 py-3">Last Run</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-warden-border">
                {schedules.map((s) => (
                  <tr key={s.id} className="hover:bg-warden-border/10">
                    <td className="px-5 py-4">
                      <Link
                        href={`/tasks/${s.task_id}`}
                        className="font-mono text-sm text-warden-accent hover:underline"
                      >
                        {s.task_id}
                      </Link>
                    </td>
                    <td className="px-5 py-4 font-mono text-xs">{s.cron}</td>
                    <td className="px-5 py-4 font-mono text-xs text-warden-muted">
                      {s.timezone}
                    </td>
                    <td className="px-5 py-4">
                      <span className={statusBadge(s.active ? "active" : "expired")}>
                        {s.active ? "active" : "inactive"}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-xs text-warden-muted">
                      {formatDate(s.next_run_at)}
                    </td>
                    <td className="px-5 py-4 text-xs text-warden-muted">
                      {formatDate(s.last_run_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
