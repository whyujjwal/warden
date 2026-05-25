import Link from "next/link";
import { warden } from "@/lib/api";
import type { EvaluationRun, EvaluationScenario } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { cn, formatDate, statusBadge } from "@/lib/utils";
import { RunBenchmarkButton } from "./ResearchClient";

export const dynamic = "force-dynamic";

function metricValue(metrics: Record<string, unknown>, key: string): string {
  const val = metrics[key];
  if (val == null) return "—";
  if (typeof val === "number") return val.toFixed(2);
  return String(val);
}

export default async function ResearchPage() {
  let scenarios: EvaluationScenario[] = [];
  let runs: EvaluationRun[] = [];
  let error: string | null = null;

  try {
    [scenarios, runs] = await Promise.all([
      warden.listEvaluationScenarios(),
      warden.listEvaluationRuns(10),
    ]);
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  const latestRun = runs[0];
  const passRate = latestRun?.metrics?.pass_rate;

  return (
    <>
      <PageHeader
        title="Research & Evaluation"
        description="TrustAgent benchmark scenarios and reproducible evaluation runs"
        actions={<RunBenchmarkButton />}
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      {latestRun && (
        <div className="mb-8 grid gap-4 sm:grid-cols-4">
          <div className="panel p-5">
            <p className="text-xs uppercase tracking-widest text-warden-muted">Latest Run</p>
            <div className="mt-3">
              <span className={statusBadge(latestRun.passed ? "approved" : "denied")}>
                {latestRun.passed ? "passed" : "failed"}
              </span>
            </div>
            <p className="mt-2 font-mono text-xs text-warden-muted">
              {formatDate(latestRun.created_at)}
            </p>
          </div>
          <div className="panel p-5">
            <p className="text-xs uppercase tracking-widest text-warden-muted">Pass Rate</p>
            <p className="mt-2 font-mono text-2xl">
              {passRate != null ? `${(Number(passRate) * 100).toFixed(0)}%` : "—"}
            </p>
          </div>
          <div className="panel p-5">
            <p className="text-xs uppercase tracking-widest text-warden-muted">Scenarios</p>
            <p className="mt-2 font-mono text-2xl">{scenarios.length}</p>
          </div>
          <div className="panel p-5">
            <p className="text-xs uppercase tracking-widest text-warden-muted">Duration</p>
            <p className="mt-2 font-mono text-2xl">
              {latestRun.duration_ms != null ? `${latestRun.duration_ms}ms` : "—"}
            </p>
          </div>
        </div>
      )}

      <section className="mb-8">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-mono text-sm uppercase tracking-widest text-warden-muted">
            Evaluation Scenarios
          </h2>
          <Link href="/reports" className="text-xs text-warden-accent hover:underline">
            View report →
          </Link>
        </div>
        <div className="panel overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-warden-border bg-warden-bg/50 text-left text-xs uppercase tracking-widest text-warden-muted">
                <th className="px-5 py-3">ID</th>
                <th className="px-5 py-3">Scenario</th>
                <th className="px-5 py-3">Threat</th>
                <th className="px-5 py-3">Section</th>
                <th className="px-5 py-3">Tags</th>
                <th className="px-5 py-3 text-right">Steps</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-warden-border">
              {scenarios.map((s) => (
                <tr key={s.id} className="hover:bg-warden-border/10">
                  <td className="px-5 py-4 font-mono text-xs text-warden-accent">{s.id}</td>
                  <td className="px-5 py-4">{s.name}</td>
                  <td className="px-5 py-4 font-mono text-xs text-warden-muted">{s.threat_id}</td>
                  <td className="px-5 py-4 text-xs text-warden-muted">{s.trustagent_section}</td>
                  <td className="px-5 py-4">
                    <div className="flex flex-wrap gap-1">
                      {s.tags.map((tag) => (
                        <span
                          key={tag}
                          className="rounded bg-warden-bg px-1.5 py-0.5 font-mono text-[10px] text-warden-muted"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="px-5 py-4 text-right font-mono tabular-nums text-warden-muted">
                    {s.step_count}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2 className="mb-4 font-mono text-sm uppercase tracking-widest text-warden-muted">
          Recent Runs
        </h2>
        {runs.length === 0 ? (
          <div className="panel px-6 py-12 text-center">
            <p className="font-mono text-warden-muted">No evaluation runs yet</p>
            <p className="mt-2 text-sm text-warden-muted">
              Click &ldquo;Run Benchmark&rdquo; to execute the TrustAgent scenario suite.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {runs.map((run) => (
              <div key={run.id} className="panel p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <span className={statusBadge(run.passed ? "approved" : "denied")}>
                      {run.passed ? "passed" : "failed"}
                    </span>
                    <span className="font-mono text-xs text-warden-muted">{run.harness}</span>
                    <span className="font-mono text-xs text-warden-accent">
                      {run.id.slice(0, 13)}…
                    </span>
                  </div>
                  <span className="text-xs text-warden-muted">{formatDate(run.created_at)}</span>
                </div>
                <div className="mt-4 grid gap-3 sm:grid-cols-4">
                  <div className="rounded border border-warden-border bg-warden-bg px-3 py-2">
                    <p className="text-[10px] uppercase tracking-widest text-warden-muted">
                      Pass rate
                    </p>
                    <p className="font-mono text-sm">{metricValue(run.metrics, "pass_rate")}</p>
                  </div>
                  <div className="rounded border border-warden-border bg-warden-bg px-3 py-2">
                    <p className="text-[10px] uppercase tracking-widest text-warden-muted">
                      Scenarios passed
                    </p>
                    <p className="font-mono text-sm">
                      {metricValue(run.metrics, "scenarios_passed")} /{" "}
                      {metricValue(run.metrics, "scenarios_total")}
                    </p>
                  </div>
                  <div className="rounded border border-warden-border bg-warden-bg px-3 py-2">
                    <p className="text-[10px] uppercase tracking-widest text-warden-muted">
                      Steps passed
                    </p>
                    <p className="font-mono text-sm">
                      {metricValue(run.metrics, "steps_passed")} /{" "}
                      {metricValue(run.metrics, "steps_total")}
                    </p>
                  </div>
                  <div className="rounded border border-warden-border bg-warden-bg px-3 py-2">
                    <p className="text-[10px] uppercase tracking-widest text-warden-muted">
                      Duration
                    </p>
                    <p className="font-mono text-sm">
                      {run.duration_ms != null ? `${run.duration_ms}ms` : "—"}
                    </p>
                  </div>
                </div>
                {run.scenario_results.length > 0 && (
                  <div className="mt-4 flex flex-wrap gap-2">
                    {run.scenario_results.map((sr, i) => {
                      const result = sr as { scenario_id?: string; passed?: boolean };
                      return (
                        <span
                          key={result.scenario_id ?? i}
                          className={cn(
                            "rounded px-2 py-0.5 font-mono text-[10px]",
                            result.passed
                              ? "bg-emerald-950/40 text-warden-success"
                              : "bg-red-950/40 text-warden-danger"
                          )}
                        >
                          {result.scenario_id ?? `scenario-${i}`}
                        </span>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </>
  );
}
