"use client";

import { useEffect, useState } from "react";
import { warden } from "@/lib/api";
import type { PolicyDocument, PolicyEvaluation } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { decisionColor, statusBadge } from "@/lib/utils";

export default function PoliciesPage() {
  const [policy, setPolicy] = useState<PolicyDocument | null>(null);
  const [rawJson, setRawJson] = useState("");
  const [evalInput, setEvalInput] = useState(
    '{\n  "action": "payment.send",\n  "amount": 5000,\n  "currency": "USD"\n}'
  );
  const [evalResult, setEvalResult] = useState<PolicyEvaluation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    warden
      .policy()
      .then((p) => {
        setPolicy(p);
        setRawJson(JSON.stringify(p, null, 2));
      })
      .catch((e) => setError(e.message));
  }, []);

  async function handleSave() {
    setError(null);
    setSaved(false);
    try {
      const doc = JSON.parse(rawJson) as PolicyDocument;
      const updated = await warden.updatePolicy(doc);
      setPolicy(updated);
      setRawJson(JSON.stringify(updated, null, 2));
      setSaved(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed");
    }
  }

  async function handleEvaluate() {
    setError(null);
    try {
      const attrs = JSON.parse(evalInput);
      const result = await warden.evaluatePolicy(attrs);
      setEvalResult(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Evaluation failed");
    }
  }

  return (
    <>
      <PageHeader
        title="Policy Engine"
        description={`Declarative rules — version ${policy?.version ?? "?"}`}
        actions={
          <button className="btn-primary" onClick={handleSave}>
            Save Policy
          </button>
        }
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}
      {saved && (
        <div className="mb-6 rounded-lg border border-emerald-900/40 bg-emerald-950/20 px-4 py-3 text-sm text-warden-success">
          Policy updated in memory
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <section>
          <h2 className="mb-3 font-mono text-xs uppercase tracking-widest text-warden-muted">
            Rules (YAML-style JSON)
          </h2>
          <textarea
            className="input min-h-[420px] resize-y font-mono text-xs leading-relaxed"
            value={rawJson}
            onChange={(e) => setRawJson(e.target.value)}
          />
        </section>

        <section>
          <h2 className="mb-3 font-mono text-xs uppercase tracking-widest text-warden-muted">
            Dry-run Evaluator
          </h2>
          <textarea
            className="input min-h-[180px] resize-y font-mono text-xs"
            value={evalInput}
            onChange={(e) => setEvalInput(e.target.value)}
          />
          <button className="btn-ghost mt-3" onClick={handleEvaluate}>
            Evaluate
          </button>

          {evalResult && (
            <div className="panel mt-4 p-4">
              <div className="flex items-center gap-3">
                <span className={statusBadge(evalResult.decision)}>{evalResult.decision}</span>
                <span className={`font-mono text-sm ${decisionColor(evalResult.decision)}`}>
                  v{evalResult.policy_version}
                </span>
              </div>
              <p className="mt-2 text-sm text-warden-muted">{evalResult.reason}</p>
              {evalResult.approvers.length > 0 && (
                <p className="mt-2 font-mono text-xs text-warden-accent">
                  Approvers: {evalResult.approvers.join(", ")}
                </p>
              )}
              {evalResult.timeout && (
                <p className="mt-1 font-mono text-xs text-warden-muted">
                  Timeout: {evalResult.timeout} → {evalResult.on_timeout}
                </p>
              )}
            </div>
          )}

          <div className="panel mt-6 p-4">
            <h3 className="font-mono text-xs uppercase tracking-widest text-warden-muted">
              Decision Types
            </h3>
            <ul className="mt-3 space-y-2 text-sm text-warden-muted">
              <li>
                <span className={statusBadge("allow")}>allow</span> — execute immediately
              </li>
              <li>
                <span className={statusBadge("pending")}>require_approval</span> — pause for human
              </li>
              <li>
                <span className={statusBadge("block")}>block</span> — deny execution
              </li>
              <li>
                <span className={statusBadge("expired")}>log_only</span> — async audit only
              </li>
            </ul>
          </div>
        </section>
      </div>
    </>
  );
}
