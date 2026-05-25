import type {
  ActionResponse,
  ActionSummary,
  AgentSummary,
  ApprovalSummary,
  AssertionSummary,
  AuditEvent,
  ConsolidateResult,
  ContextRef,
  CreateScheduleRequest,
  DashboardStats,
  EvaluateRetrievalRequest,
  EvaluateRetrievalResponse,
  EvaluationRun,
  EvaluationScenario,
  ExperimentReport,
  KillSwitchStatus,
  MemoryStats,
  MemoryWriteRequest,
  MemoryWriteResponse,
  PolicyDocument,
  PolicyEvaluation,
  QueueStatus,
  RateLimitStatus,
  RegisterContextRequest,
  RegisterContextResponse,
  Schedule,
  SessionMemoryRisk,
  SessionSummary,
  TaskDefinition,
  TaskRun,
  TaxonomyLive,
  TaxonomyMatrix,
  TraceNode,
  TriggerTaskRequest,
} from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8001";

export const WARDEN_API_URL = API_URL;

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
  agentActions: (id: string, limit = 100) =>
    api<ActionSummary[]>(`/v1/agents/${id}/actions?limit=${limit}`),
  agentRateLimit: (id: string) => api<RateLimitStatus>(`/v1/agents/${id}/ratelimit`),
  resetAgentRateLimit: (id: string) =>
    api<{ status: string }>(`/v1/agents/${id}/ratelimit`, { method: "DELETE" }),
  traces: (limit = 50) => api<TraceNode[]>(`/v1/traces?limit=${limit}`),
  trace: (id: string) => api<TraceNode>(`/v1/traces/${id}`),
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

  listSessions: (agentId?: string, limit = 50) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (agentId) params.set("agent_id", agentId);
    return api<SessionSummary[]>(`/v1/sessions?${params}`);
  },
  getSession: (id: string) => api<SessionSummary>(`/v1/sessions/${id}`),
  getSessionMemoryRisk: (id: string) =>
    api<SessionMemoryRisk>(`/v1/sessions/${id}/memory-risk`),
  registerContext: (body: RegisterContextRequest) =>
    api<RegisterContextResponse>("/v1/memory/context/register", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listAssertions: (agentId?: string, domain?: string, limit = 100) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (agentId) params.set("agent_id", agentId);
    if (domain) params.set("domain", domain);
    return api<AssertionSummary[]>(`/v1/memory/assertions?${params}`);
  },
  verifyAssertion: (id: string, verifier: string, approved = true) =>
    api<AssertionSummary>(`/v1/memory/assertions/${id}/verify`, {
      method: "POST",
      body: JSON.stringify({ verifier, approved }),
    }),
  requestMemoryWrite: (body: MemoryWriteRequest) =>
    api<MemoryWriteResponse>("/v1/memory/writes/request", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  evaluateRetrieval: (body: EvaluateRetrievalRequest) =>
    api<EvaluateRetrievalResponse>("/v1/memory/retrieve/evaluate", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listSessionContextRefs: (sessionId: string, limit = 100) =>
    api<ContextRef[]>(`/v1/sessions/${sessionId}/context-refs?limit=${limit}`),
  consolidateAssertions: (agentId: string, domain?: string) => {
    const params = new URLSearchParams({ agent_id: agentId });
    if (domain) params.set("domain", domain);
    return api<ConsolidateResult>(`/v1/memory/assertions/consolidate?${params}`, {
      method: "POST",
    });
  },

  getTaxonomy: () => api<TaxonomyMatrix>("/v1/research/taxonomy"),
  getTaxonomyLive: () => api<TaxonomyLive>("/v1/research/taxonomy/live"),
  getMemoryStats: () => api<MemoryStats>("/v1/dashboard/memory-stats"),
  listEvaluationScenarios: () => api<EvaluationScenario[]>("/v1/evaluation/scenarios"),
  runEvaluation: (body?: { base_url?: string; scenario_ids?: string[] }) =>
    api<EvaluationRun>("/v1/evaluation/runs", {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    }),
  listEvaluationRuns: (limit = 20) =>
    api<EvaluationRun[]>(`/v1/evaluation/runs?limit=${limit}`),
  getExperimentReport: () => api<ExperimentReport>("/v1/reports/experiment/latest"),

  listTasks: () => api<TaskDefinition[]>("/v1/tasks"),
  getTask: (id: string) => api<TaskDefinition>(`/v1/tasks/${id}`),
  triggerTask: (id: string, body?: TriggerTaskRequest) =>
    api<TaskRun>(`/v1/tasks/${id}/trigger`, {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    }),
  listRuns: (params?: { task_id?: string; status?: string; limit?: number }) => {
    const q = new URLSearchParams();
    if (params?.task_id) q.set("task_id", params.task_id);
    if (params?.status) q.set("status", params.status);
    if (params?.limit) q.set("limit", String(params.limit));
    const qs = q.toString();
    return api<TaskRun[]>(`/v1/runs${qs ? `?${qs}` : ""}`);
  },
  getRun: (id: string) => api<TaskRun>(`/v1/runs/${id}`),
  cancelRun: (id: string) =>
    api<TaskRun>(`/v1/runs/${id}/cancel`, { method: "POST" }),
  replayRun: (id: string) =>
    api<TaskRun>(`/v1/runs/${id}/replay`, { method: "POST" }),
  listSchedules: (taskId?: string) => {
    const qs = taskId ? `?task_id=${encodeURIComponent(taskId)}` : "";
    return api<Schedule[]>(`/v1/schedules${qs}`);
  },
  createSchedule: (body: CreateScheduleRequest) =>
    api<Schedule>("/v1/schedules", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listQueues: () => api<QueueStatus[]>("/v1/queues"),
  pauseQueue: (name: string) =>
    api<QueueStatus>(`/v1/queues/${encodeURIComponent(name)}/pause`, { method: "POST" }),
  resumeQueue: (name: string) =>
    api<QueueStatus>(`/v1/queues/${encodeURIComponent(name)}/resume`, { method: "POST" }),
};
