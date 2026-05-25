"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LivePulse } from "./LivePulse";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/", label: "Overview", icon: "◈" },
  { href: "/inbox", label: "Inbox", icon: "◎" },
  { href: "/agents", label: "Fleet", icon: "⬡" },
  { href: "/traces", label: "Traces", icon: "↔" },
  { href: "/sessions", label: "Sessions", icon: "◉" },
  { href: "/memory", label: "Memory", icon: "◫" },
  { href: "/policies", label: "Policies", icon: "⬢" },
  { href: "/audit", label: "Audit", icon: "⛓" },
  { href: "/killswitch", label: "Kill Switch", icon: "⊘" },
  { href: "/simulate", label: "Simulate", icon: "▶" },
];

const ORCHESTRATOR_NAV = [
  { href: "/tasks", label: "Tasks", icon: "⎈" },
  { href: "/runs", label: "Runs", icon: "⟳" },
  { href: "/schedules", label: "Schedules", icon: "⏱" },
  { href: "/queues", label: "Queues", icon: "▥" },
];

const RESEARCH_NAV = [
  { href: "/threats", label: "Threats", icon: "⚠" },
  { href: "/research", label: "Research", icon: "◧" },
  { href: "/reports", label: "Reports", icon: "▤" },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="fixed inset-y-0 left-0 z-40 flex w-56 flex-col border-r border-warden-border bg-warden-surface/95 backdrop-blur-md">
      <div className="border-b border-warden-border px-5 py-6">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded border border-warden-accent/40 bg-amber-950/30 font-mono text-sm text-warden-accent">
            W
          </div>
          <div>
            <h1 className="font-mono text-sm font-semibold tracking-widest text-warden-text">WARDEN</h1>
            <p className="text-[10px] uppercase tracking-[0.2em] text-warden-muted">Control Plane</p>
          </div>
        </div>
      </div>

      <nav className="flex-1 space-y-0.5 p-3">
        {NAV.map((item) => {
          const active =
            pathname === item.href ||
            (item.href !== "/" && pathname.startsWith(`${item.href}/`));
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm transition-all",
                active
                  ? "bg-amber-950/30 text-warden-accent border border-amber-900/30"
                  : "text-warden-muted hover:bg-warden-border/30 hover:text-warden-text"
              )}
            >
              <span className="font-mono text-base opacity-70">{item.icon}</span>
              {item.label}
            </Link>
          );
        })}

        <div className="pt-4">
          <p className="mb-2 px-3 font-mono text-[10px] uppercase tracking-[0.2em] text-warden-muted">
            Orchestrator
          </p>
          {ORCHESTRATOR_NAV.map((item) => {
            const active =
              pathname === item.href ||
              (item.href !== "/" && pathname.startsWith(`${item.href}/`));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm transition-all",
                  active
                    ? "bg-amber-950/30 text-warden-accent border border-amber-900/30"
                    : "text-warden-muted hover:bg-warden-border/30 hover:text-warden-text"
                )}
              >
                <span className="font-mono text-base opacity-70">{item.icon}</span>
                {item.label}
              </Link>
            );
          })}
        </div>

        <div className="pt-4">
          <p className="mb-2 px-3 font-mono text-[10px] uppercase tracking-[0.2em] text-warden-muted">
            Research
          </p>
          {RESEARCH_NAV.map((item) => {
            const active =
              pathname === item.href ||
              (item.href !== "/" && pathname.startsWith(`${item.href}/`));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm transition-all",
                  active
                    ? "bg-amber-950/30 text-warden-accent border border-amber-900/30"
                    : "text-warden-muted hover:bg-warden-border/30 hover:text-warden-text"
                )}
              >
                <span className="font-mono text-base opacity-70">{item.icon}</span>
                {item.label}
              </Link>
            );
          })}
        </div>
      </nav>

      <div className="border-t border-warden-border p-4">
        <LivePulse />
        <p className="mt-3 font-mono text-[10px] leading-relaxed text-warden-muted">
          Oversight &amp; accountability
          <br />
          for AI agent fleets
        </p>
      </div>
    </aside>
  );
}
