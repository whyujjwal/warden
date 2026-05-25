export type Decision = "allow" | "require_approval" | "block" | "log_only";
export type ApprovalStatus = "pending" | "approved" | "denied" | "edited" | "expired";

export interface DashboardStats {
  pending_approvals: number;
  total_agents: number;
  total_actions: number;
  audit_events: number;
  chain_valid: boolean;
  kill_switch_active: boolean;
  global_halt: boolean;
  quarantined_count: number;
  avg_risk_score: number;
  rate_limited_agents: number;
}

export interface AgentSummary {
  id: string;
  name: string;
  environment: string;
  status: string;
  identity_key: string;
  scopes: unknown[];
  created_at: string;
  action_count: number;
  rate_limit_count?: number | null;
  rate_limit_limit?: number | null;
}

export interface ActionSummary {
  id: string;
  agent_id: string;
  type: string;
  payload: Record<string, unknown>;
  decision: string | null;
  risk_score: number | null;
  trace_id: string | null;
  parent_trace_id: string | null;
  session_id: string | null;
  reasoning: string | null;
  proposed_at: string;
}

export interface TraceNode {
  trace_id: string;
  agent_id: string;
  actions: ActionSummary[];
  started_at: string;
  ended_at: string | null;
  total_risk: number;
  decisions: Record<string, number>;
}

export interface RateLimitStatus {
  agent_id: string;
  count: number;
  limit: number;
  window_seconds: number;
  allowed: boolean;
}

export interface ApprovalSummary {
  id: string;
  action_id: string;
  status: ApprovalStatus;
  assignee_role: string | null;
  channel: string | null;
  expires_at: string | null;
  created_at: string;
  action_type: string | null;
  action_payload: Record<string, unknown> | null;
  risk_score?: number | null;
  reasoning?: string | null;
  callback_url?: string | null;
  callback_status?: string | null;
}

export interface AuditEvent {
  id: string;
  seq: number;
  action_id: string | null;
  event_type: string;
  actor: string | null;
  policy_version: number | null;
  payload_snapshot: Record<string, unknown>;
  prev_hash: string;
  hash: string;
  created_at: string;
}

export interface PolicyRule {
  match: Record<string, string>;
  when: Record<string, unknown>;
  decision: Decision;
  approvers: string[];
  timeout: string | null;
  on_timeout: string;
  risk_tier: string;
}

export interface PolicyDocument {
  version: number;
  rules: PolicyRule[];
}

export interface KillSwitchStatus {
  global_halt: boolean;
  quarantined_agents: string[];
  active: boolean;
}

export interface PolicyEvaluation {
  decision: Decision;
  policy_version: number;
  reason: string;
  approvers: string[];
  timeout: string | null;
  on_timeout: string;
}

export interface ActionResponse {
  action_id: string;
  decision: Decision;
  approval_id: string | null;
  message: string;
  risk_score?: number | null;
  risk_tier?: string | null;
  policy_version?: number | null;
  trace_id?: string | null;
  idempotent_replay?: boolean;
  rate_limit_remaining?: number | null;
}
