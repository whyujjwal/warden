import Link from "next/link";
import { warden } from "@/lib/api";
import type { ExperimentReport } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { formatDate, statusBadge } from "@/lib/utils";
import { DownloadReportButton } from "./DownloadReportButton";

export const dynamic = "force-dynamic";

export default async function ReportsPage() {
  let report: ExperimentReport | null = null;
  let error: string | null = null;

  try {
    report = await warden.getExperimentReport();
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  return (
    <>
      <PageHeader
        title="Experiment Report"
        description="Latest TrustAgent evaluation artifact — exportable research output"
        actions={
          report && (
            <div className="flex gap-2">
              <DownloadReportButton report={report} />
              <Link href="/research" className="btn-ghost">
                Run Benchmark
              </Link>
            </div>
          )
        }
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      {report && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="panel p-5">
              <p className="text-xs uppercase tracking-widest text-warden-muted">Generated</p>
              <p className="mt-2 text-sm">{formatDate(report.generated_at)}</p>
            </div>
            <div className="panel p-5">
              <p className="text-xs uppercase tracking-widest text-warden-muted">Audit Chain</p>
              <div className="mt-3">
                <span className={statusBadge(report.audit.chain_valid ? "approved" : "denied")}>
                  {report.audit.chain_valid ? "valid" : "invalid"}
                </span>
              </div>
              <p className="mt-2 font-mono text-xs text-warden-muted">
                {report.audit.event_count} events
              </p>
            </div>
            <div className="panel p-5">
              <p className="text-xs uppercase tracking-widest text-warden-muted">
                Threat Coverage
              </p>
              <p className="mt-2 font-mono text-2xl">
                {report.threat_coverage.coverage_pct}%
              </p>
              <p className="mt-1 text-xs text-warden-muted">
                {report.threat_coverage.implemented_controls} /{" "}
                {report.threat_coverage.total_mapped} controls
              </p>
            </div>
            <div className="panel p-5">
              <p className="text-xs uppercase tracking-widest text-warden-muted">
                Latest Evaluation
              </p>
              {report.evaluation_run ? (
                <>
                  <div className="mt-3">
                    <span
                      className={statusBadge(
                        report.evaluation_run.passed ? "approved" : "denied"
                      )}
                    >
                      {report.evaluation_run.passed ? "passed" : "failed"}
                    </span>
                  </div>
                  <p className="mt-2 font-mono text-xs text-warden-muted">
                    {formatDate(report.evaluation_run.created_at)}
                  </p>
                </>
              ) : (
                <p className="mt-2 text-sm text-warden-muted">No runs yet</p>
              )}
            </div>
          </div>

          <section className="panel p-6">
            <h2 className="font-mono text-xs uppercase tracking-widest text-warden-muted">
              Memory Governance
            </h2>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {Object.entries(report.memory_governance).map(([key, value]) => (
                <div
                  key={key}
                  className="rounded border border-warden-border bg-warden-bg px-4 py-3"
                >
                  <p className="text-[10px] uppercase tracking-widest text-warden-muted">
                    {key.replace(/_/g, " ")}
                  </p>
                  <p className="mt-1 font-mono text-sm tabular-nums">{String(value)}</p>
                </div>
              ))}
            </div>
          </section>

          {report.evaluation_run && (
            <section className="panel p-6">
              <h2 className="font-mono text-xs uppercase tracking-widest text-warden-muted">
                Evaluation Metrics
              </h2>
              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {Object.entries(report.evaluation_run.metrics).map(([key, value]) => (
                  <div
                    key={key}
                    className="rounded border border-warden-border bg-warden-bg px-4 py-3"
                  >
                    <p className="text-[10px] uppercase tracking-widest text-warden-muted">
                      {key.replace(/_/g, " ")}
                    </p>
                    <p className="mt-1 font-mono text-sm tabular-nums">{String(value)}</p>
                  </div>
                ))}
              </div>
            </section>
          )}

          <section className="panel p-6">
            <h2 className="mb-4 font-mono text-xs uppercase tracking-widest text-warden-muted">
              Full Report
            </h2>
            <pre className="overflow-x-auto rounded border border-warden-border bg-warden-bg p-4 font-mono text-[11px] leading-relaxed text-warden-muted">
              {JSON.stringify(report, null, 2)}
            </pre>
          </section>
        </div>
      )}
    </>
  );
}
