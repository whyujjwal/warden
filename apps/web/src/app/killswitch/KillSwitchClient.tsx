"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { warden } from "@/lib/api";
import type { KillSwitchStatus } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";

export function KillSwitchClient() {
  const searchParams = useSearchParams();
  const prefillAgent = searchParams.get("agent") || "";

  const [status, setStatus] = useState<KillSwitchStatus | null>(null);
  const [agentId, setAgentId] = useState(prefillAgent);
  const [loading, setLoading] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      setStatus(await warden.killSwitchStatus());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load status");
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function act(fn: () => Promise<unknown>, label: string) {
    setLoading(label);
    setError(null);
    setMessage(null);
    try {
      await fn();
      setMessage(`${label} succeeded`);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action failed");
    } finally {
      setLoading(null);
    }
  }

  return (
    <>
      <PageHeader
        title="Kill Switch"
        description="Emergency stop — global halt or per-agent quarantine"
      />

      {status?.active && (
        <div className="mb-6 animate-pulse-slow rounded-lg border-2 border-red-800/60 bg-red-950/30 px-6 py-5">
          <p className="font-mono text-lg font-semibold text-warden-danger">SYSTEM HALTED</p>
          <p className="mt-1 text-sm text-red-200">
            {status.global_halt && "Global kill switch is active. "}
            {status.quarantined_agents.length > 0 &&
              `${status.quarantined_agents.length} agent(s) quarantined.`}
          </p>
        </div>
      )}

      {error && (
        <div className="mb-4 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}
      {message && (
        <div className="mb-4 rounded-lg border border-emerald-900/40 bg-emerald-950/20 px-4 py-3 text-sm text-warden-success">
          {message}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="panel p-6">
          <h2 className="font-mono text-sm uppercase tracking-widest text-warden-danger">
            Global Halt
          </h2>
          <p className="mt-2 text-sm text-warden-muted">
            Immediately blocks all agent actions fleet-wide.
          </p>
          <div className="mt-6 flex gap-3">
            <button
              className="btn-danger flex-1"
              disabled={!!loading}
              onClick={() => act(() => warden.triggerGlobalKillSwitch(), "Global halt")}
            >
              {loading === "Global halt" ? "Triggering…" : "Trigger Global Halt"}
            </button>
            <button
              className="btn-ghost flex-1"
              disabled={!!loading}
              onClick={() => act(() => warden.resetKillSwitch(), "Reset")}
            >
              {loading === "Reset" ? "Resetting…" : "Reset All"}
            </button>
          </div>
        </section>

        <section className="panel p-6">
          <h2 className="font-mono text-sm uppercase tracking-widest text-warden-accent">
            Agent Quarantine
          </h2>
          <input
            className="input mt-4"
            placeholder="Agent UUID"
            value={agentId}
            onChange={(e) => setAgentId(e.target.value)}
          />
          <button
            className="btn-primary mt-3 w-full"
            disabled={!!loading || !agentId}
            onClick={() => act(() => warden.triggerAgentKillSwitch(agentId), "Quarantine")}
          >
            {loading === "Quarantine" ? "Quarantining…" : "Quarantine Agent"}
          </button>
        </section>
      </div>

      {status && status.quarantined_agents.length > 0 && (
        <section className="panel mt-6 p-6">
          <h2 className="font-mono text-xs uppercase tracking-widest text-warden-muted">
            Quarantined Agents
          </h2>
          <ul className="mt-3 space-y-2">
            {status.quarantined_agents.map((id) => (
              <li key={id} className="font-mono text-sm text-warden-danger">
                {id}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
