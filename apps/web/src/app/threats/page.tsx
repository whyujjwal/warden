import { warden } from "@/lib/api";
import type { TaxonomyLive, ThreatEntry } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { cn } from "@/lib/utils";

export const dynamic = "force-dynamic";

function ThreatRow({ threat, activity }: { threat: ThreatEntry; activity: number }) {
  return (
    <tr className="hover:bg-warden-border/10">
      <td className="px-5 py-4 font-mono text-xs text-warden-accent">{threat.id}</td>
      <td className="px-5 py-4">
        <p className="text-sm">{threat.threat}</p>
        <p className="mt-0.5 text-xs text-warden-muted">{threat.trustagent_section}</p>
      </td>
      <td className="px-5 py-4 font-mono text-xs text-warden-muted">{threat.module}</td>
      <td className="px-5 py-4 text-sm text-warden-muted">{threat.warden_control}</td>
      <td className="px-5 py-4">
        <span
          className={cn(
            "inline-flex items-center rounded px-2 py-0.5 text-xs font-mono uppercase tracking-wider",
            threat.implemented
              ? "bg-emerald-950/60 text-warden-success border border-emerald-800/40"
              : "bg-slate-900/60 text-warden-muted border border-warden-border"
          )}
        >
          {threat.implemented ? "implemented" : "planned"}
        </span>
      </td>
      <td className="px-5 py-4 text-right">
        <span
          className={cn(
            "font-mono text-sm tabular-nums",
            activity > 0 ? "text-warden-accent" : "text-warden-muted"
          )}
        >
          {activity}
        </span>
      </td>
    </tr>
  );
}

function ThreatTable({
  title,
  threats,
  activity,
}: {
  title: string;
  threats: ThreatEntry[];
  activity: Record<string, number>;
}) {
  return (
    <section className="panel overflow-hidden">
      <div className="border-b border-warden-border bg-warden-bg/50 px-5 py-3">
        <h2 className="font-mono text-xs uppercase tracking-widest text-warden-muted">{title}</h2>
        <p className="mt-1 text-xs text-warden-muted">{threats.length} threats mapped</p>
      </div>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-warden-border text-left text-xs uppercase tracking-widest text-warden-muted">
            <th className="px-5 py-3">ID</th>
            <th className="px-5 py-3">Threat</th>
            <th className="px-5 py-3">Module</th>
            <th className="px-5 py-3">Warden Control</th>
            <th className="px-5 py-3">Status</th>
            <th className="px-5 py-3 text-right">Activity</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-warden-border">
          {threats.map((t) => (
            <ThreatRow key={t.id} threat={t} activity={activity[t.id] ?? 0} />
          ))}
        </tbody>
      </table>
    </section>
  );
}

export default async function ThreatsPage() {
  let taxonomy: TaxonomyLive | null = null;
  let error: string | null = null;

  try {
    taxonomy = await warden.getTaxonomyLive();
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  const implemented = taxonomy
    ? [...taxonomy.intrinsic, ...taxonomy.extrinsic].filter((t) => t.implemented).length
    : 0;
  const totalActivity = taxonomy
    ? Object.values(taxonomy.threat_activity).reduce((sum, n) => sum + n, 0)
    : 0;

  return (
    <>
      <PageHeader
        title="TrustAgent Threat Matrix"
        description={
          taxonomy
            ? `${taxonomy.source} — live audit activity per mapped threat`
            : "TrustAgent taxonomy with Warden control mapping"
        }
        actions={
          taxonomy && (
            <div className="flex flex-wrap gap-2">
              <div className="rounded-md border border-warden-border bg-warden-bg px-3 py-1.5 font-mono text-xs text-warden-muted">
                {implemented}/{taxonomy.total_threats} controls
              </div>
              <div className="rounded-md border border-amber-900/30 bg-amber-950/20 px-3 py-1.5 font-mono text-xs text-warden-accent">
                {totalActivity} audit events
              </div>
            </div>
          )
        }
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      {taxonomy && (
        <div className="space-y-8">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="panel p-5">
              <p className="text-xs uppercase tracking-widest text-warden-muted">Modules</p>
              <p className="mt-2 font-mono text-2xl">{taxonomy.modules.length}</p>
              <p className="mt-2 text-xs text-warden-muted">{taxonomy.modules.join(", ")}</p>
            </div>
            <div className="panel p-5">
              <p className="text-xs uppercase tracking-widest text-warden-muted">Intrinsic</p>
              <p className="mt-2 font-mono text-2xl">{taxonomy.intrinsic.length}</p>
              <p className="mt-2 text-xs text-warden-muted">Internal agent threats</p>
            </div>
            <div className="panel p-5">
              <p className="text-xs uppercase tracking-widest text-warden-muted">Extrinsic</p>
              <p className="mt-2 font-mono text-2xl">{taxonomy.extrinsic.length}</p>
              <p className="mt-2 text-xs text-warden-muted">Environment &amp; interaction threats</p>
            </div>
          </div>

          <ThreatTable
            title="Intrinsic Threats"
            threats={taxonomy.intrinsic}
            activity={taxonomy.threat_activity}
          />
          <ThreatTable
            title="Extrinsic Threats"
            threats={taxonomy.extrinsic}
            activity={taxonomy.threat_activity}
          />
        </div>
      )}
    </>
  );
}
