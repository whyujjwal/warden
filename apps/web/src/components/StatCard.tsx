import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value: string | number;
  sub?: string;
  variant?: "default" | "warning" | "danger" | "success";
  delay?: number;
}

export function StatCard({ label, value, sub, variant = "default", delay = 0 }: StatCardProps) {
  const border =
    variant === "warning"
      ? "border-amber-900/40"
      : variant === "danger"
        ? "border-red-900/40"
        : variant === "success"
          ? "border-emerald-900/40"
          : "border-warden-border";

  return (
    <div
      className={cn("panel p-5 animate-slide-up opacity-0", border)}
      style={{ animationDelay: `${delay}ms`, animationFillMode: "forwards" }}
    >
      <p className="text-xs uppercase tracking-widest text-warden-muted">{label}</p>
      <p className="mt-2 font-mono text-3xl font-semibold tabular-nums">{value}</p>
      {sub && <p className="mt-1 text-xs text-warden-muted">{sub}</p>}
    </div>
  );
}
