"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { warden } from "@/lib/api";

export function RunBenchmarkButton() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runBenchmark() {
    setLoading(true);
    setError(null);
    try {
      await warden.runEvaluation();
      router.refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Benchmark failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <button className="btn-primary" disabled={loading} onClick={runBenchmark}>
        {loading ? "Running…" : "Run Benchmark"}
      </button>
      {error && (
        <p className="mt-2 text-xs text-warden-danger">{error}</p>
      )}
    </div>
  );
}
