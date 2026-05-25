import clsx from "clsx";

export function cn(...inputs: (string | boolean | undefined | null)[]) {
  return clsx(inputs);
}

export function formatDate(iso: string | null) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function truncateHash(hash: string, len = 12) {
  return hash.length > len ? `${hash.slice(0, len)}…` : hash;
}

export function decisionColor(decision: string) {
  switch (decision) {
    case "allow":
    case "approved":
      return "text-warden-success";
    case "require_approval":
    case "pending":
      return "text-warden-accent";
    case "block":
    case "denied":
      return "text-warden-danger";
    default:
      return "text-warden-muted";
  }
}

export function riskTier(score: number | null | undefined): "low" | "medium" | "high" | "critical" {
  if (score == null) return "low";
  if (score >= 0.85) return "critical";
  if (score >= 0.6) return "high";
  if (score >= 0.3) return "medium";
  return "low";
}

export function statusBadge(status: string) {
  const base = "inline-flex items-center rounded px-2 py-0.5 text-xs font-mono uppercase tracking-wider";
  switch (status) {
    case "active":
    case "approved":
    case "allow":
      return cn(base, "bg-emerald-950/60 text-warden-success border border-emerald-800/40");
    case "pending":
    case "require_approval":
      return cn(base, "bg-amber-950/60 text-warden-accent border border-amber-800/40");
    case "quarantined":
    case "denied":
    case "block":
      return cn(base, "bg-red-950/60 text-warden-danger border border-red-800/40");
    case "expired":
      return cn(base, "bg-slate-900/60 text-warden-muted border border-warden-border");
    case "executing":
    case "queued":
      return cn(base, "bg-sky-950/60 text-warden-info border border-sky-800/40");
    case "completed":
      return cn(base, "bg-emerald-950/60 text-warden-success border border-emerald-800/40");
    case "failed":
    case "crashed":
    case "timed_out":
      return cn(base, "bg-red-950/60 text-warden-danger border border-red-800/40");
    case "canceled":
      return cn(base, "bg-slate-900/60 text-warden-muted border border-warden-border");
    case "waiting":
    case "waiting_approval":
    case "delayed":
      return cn(base, "bg-amber-950/60 text-warden-accent border border-amber-800/40");
    default:
      return cn(base, "bg-slate-900/60 text-warden-muted border border-warden-border");
  }
}
