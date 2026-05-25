"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { warden } from "@/lib/api";

export function TriggerTaskForm({ taskId }: { taskId: string }) {
  const router = useRouter();
  const [payload, setPayload] = useState('{\n  "source": "dashboard"\n}');
  const [tags, setTags] = useState("dashboard");
  const [delaySeconds, setDelaySeconds] = useState("");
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
      const run = await warden.triggerTask(taskId, {
        payload: parsed,
        tags: tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        delay_seconds: delaySeconds ? Number(delaySeconds) : undefined,
      });
      router.push(`/runs/${run.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Trigger failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="panel space-y-4 p-5">
      <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
        Trigger Run
      </h2>
      <div>
        <label className="mb-1 block text-xs uppercase tracking-widest text-warden-muted">
          Payload (JSON)
        </label>
        <textarea
          className="input min-h-[120px] font-mono text-xs"
          value={payload}
          onChange={(e) => setPayload(e.target.value)}
        />
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="mb-1 block text-xs uppercase tracking-widest text-warden-muted">
            Tags (comma-separated)
          </label>
          <input className="input" value={tags} onChange={(e) => setTags(e.target.value)} />
        </div>
        <div>
          <label className="mb-1 block text-xs uppercase tracking-widest text-warden-muted">
            Delay (seconds)
          </label>
          <input
            className="input"
            type="number"
            min={0}
            placeholder="0"
            value={delaySeconds}
            onChange={(e) => setDelaySeconds(e.target.value)}
          />
        </div>
      </div>
      {error && <p className="text-xs text-warden-danger">{error}</p>}
      <button type="submit" className="btn-primary" disabled={loading}>
        {loading ? "Triggering…" : "Trigger Task"}
      </button>
    </form>
  );
}
