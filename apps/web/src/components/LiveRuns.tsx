"use client";

import { useRouter } from "next/navigation";
import { useLiveRuns } from "@/lib/useLiveRuns";
import { cn } from "@/lib/utils";

export function LiveRuns({ refreshOnEvent = true }: { refreshOnEvent?: boolean }) {
  const router = useRouter();
  const { connected, events } = useLiveRuns(
    refreshOnEvent
      ? (ev) => {
          if (ev.kind !== "ping") router.refresh();
        }
      : undefined,
  );

  const latest = events.find((e) => e.kind !== "ping");

  return (
    <div className="flex items-center gap-2 rounded-md border border-warden-border bg-warden-surface/60 px-2.5 py-1">
      <span
        className={cn(
          "h-2 w-2 rounded-full transition-colors",
          connected ? "bg-sky-400 animate-pulse" : "bg-warden-muted",
        )}
      />
      <span className="font-mono text-[10px] uppercase tracking-widest text-warden-muted">
        {connected ? "runs live" : "runs offline"}
      </span>
      {latest && (
        <span className="font-mono text-[10px] text-warden-info">
          · {latest.kind.replace("run.", "")}
        </span>
      )}
    </div>
  );
}
