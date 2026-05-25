import type {
  ActionResponse,
  AgentSummary,
  ApprovalSummary,
  AuditEvent,
  DashboardStats,
  KillSwitchStatus,
  PolicyDocument,
  PolicyEvaluation,
} from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `API error ${res.status}`);
  }
  return res.json();
}

export const warden = {
  dashboard: () => api<DashboardStats>("/v1/dashboard/stats"),
  agents: () => api<AgentSummary[]>("/v1/agents"),
  agent: (id: string) => api<AgentSummary>(`/v1/agents/${id}`),
  approvals: (status?: string) =>
    api<ApprovalSummary[]>(`/v1/approvals${status ? `?status=${status}` : ""}`),
  decideApproval: (id: string, approved: boolean) =>
    api<{ message: string; status: string }>(`/v1/approvals/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ approved }),
    }),
  auditEvents: (limit = 100) => api<AuditEvent[]>(`/v1/audit/events?limit=${limit}`),
  verifyAudit: () => api<{ valid: boolean; event_count: number }>("/v1/audit/verify"),
  policy: () => api<PolicyDocument>("/v1/policies/current"),
  updatePolicy: (doc: PolicyDocument) =>
    api<PolicyDocument>("/v1/policies/current", {
      method: "PUT",
      body: JSON.stringify(doc),
    }),
  evaluatePolicy: (attributes: Record<string, unknown>) =>
    api<PolicyEvaluation>("/v1/policy/evaluate", {
      method: "POST",
      body: JSON.stringify({ attributes }),
    }),
  requestAction: (body: {
    agent_id: string;
    type: string;
    payload?: Record<string, unknown>;
  }) =>
    api<ActionResponse>("/v1/actions/request", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  killSwitchStatus: () => api<KillSwitchStatus>("/v1/killswitch/status"),
  triggerGlobalKillSwitch: () =>
    api<{ status: string }>("/v1/killswitch/global", { method: "POST" }),
  triggerAgentKillSwitch: (agentId: string) =>
    api<{ status: string }>(`/v1/killswitch/agents/${agentId}`, { method: "POST" }),
  resetKillSwitch: () => api<{ status: string }>("/v1/killswitch", { method: "DELETE" }),
  health: () => api<{ status: string; version: string }>("/health"),
};
