"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { warden } from "@/lib/api";
import type { TaskDefinition } from "@/lib/types";

export function CreateScheduleForm({ tasks }: { tasks: TaskDefinition[] }) {
  const router = useRouter();
  const [taskId, setTaskId] = useState(tasks[0]?.id ?? "");
  const [cron, setCron] = useState("0 * * * *");
  const [timezone, setTimezone] = useState("UTC");
  const [payload, setPayload] = useState("{}");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      let parsed: Record<string, unknown> = {};
      if (payload.trim()) {
        parsed = JSON.parse(payload);
      }
      await warden.createSchedule({
        task_id: taskId,
        cron,
        timezone,
        payload: parsed,
        active: true,
      });
      router.refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Create failed");
    } finally {
      setLoading(false);
    }
  }

  if (tasks.length === 0) {
    return (
      <div className="panel px-5 py-8 text-center text-sm text-warden-muted">
        Register a task before creating schedules
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="panel space-y-4 p-5">
      <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
        New Schedule
      </h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="mb-1 block text-xs uppercase tracking-widest text-warden-muted">
            Task
          </label>
          <select
            className="input"
            value={taskId}
            onChange={(e) => setTaskId(e.target.value)}
          >
            {tasks.map((t) => (
              <option key={t.id} value={t.id}>
                {t.id} — {t.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs uppercase tracking-widest text-warden-muted">
            Cron
          </label>
          <input className="input font-mono" value={cron} onChange={(e) => setCron(e.target.value)} />
        </div>
        <div>
          <label className="mb-1 block text-xs uppercase tracking-widest text-warden-muted">
            Timezone
          </label>
          <input
            className="input"
            value={timezone}
            onChange={(e) => setTimezone(e.target.value)}
          />
        </div>
        <div>
          <label className="mb-1 block text-xs uppercase tracking-widest text-warden-muted">
            Payload (JSON)
          </label>
          <input className="input font-mono text-xs" value={payload} onChange={(e) => setPayload(e.target.value)} />
        </div>
      </div>
      {error && <p className="text-xs text-warden-danger">{error}</p>}
      <button type="submit" className="btn-primary" disabled={loading}>
        {loading ? "Creating…" : "Create Schedule"}
      </button>
    </form>
  );
}
