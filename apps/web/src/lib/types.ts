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
}
