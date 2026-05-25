"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { warden } from "@/lib/api";

export function TriggerTestButton({ taskId }: { taskId: string }) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function trigger() {
    setLoading(true);
    setError(null);
    try {
      const run = await warden.triggerTask(taskId, {
        payload: { source: "dashboard", test: true },
        tags: ["test", "dashboard"],
      });
      router.push(`/runs/${run.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Trigger failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <button className="btn-primary" disabled={loading} onClick={trigger}>
        {loading ? "Triggering…" : "Trigger Test Run"}
      </button>
      {error && <p className="mt-2 text-xs text-warden-danger">{error}</p>}
    </div>
  );
}
