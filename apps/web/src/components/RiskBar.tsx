import { cn, riskTier } from "@/lib/utils";

export function RiskBar({ score }: { score: number | null | undefined }) {
  const value = score ?? 0;
  const pct = Math.max(2, Math.min(100, value * 100));
  const tier = riskTier(score);

  const barColor =
    tier === "critical"
      ? "bg-warden-danger"
      : tier === "high"
        ? "bg-orange-500"
        : tier === "medium"
          ? "bg-warden-accent"
          : "bg-emerald-500";

  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-warden-border">
        <div className={cn("h-full transition-all", barColor)} style={{ width: `${pct}%` }} />
      </div>
      <span className="font-mono text-xs tabular-nums text-warden-muted">
        {value.toFixed(2)}
      </span>
    </div>
  );
}
