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

export interface SessionSummary {
  id: string;
  agent_id: string;
  harness: string | null;
  status: string;
  memory_risk_score: number | null;
  turn_count: number;
  session_metadata: Record<string, unknown>;
  started_at: string | null;
  ended_at: string | null;
  context_ref_count: number;
  assertion_count: number;
}

export interface SessionMemoryRisk {
  session_id: string;
  memory_risk_score: number;
  turn_count: number;
  risk_level: "low" | "medium" | "high";
  misuse_risk: number;
  context_ref_count: number;
  recommendation: string;
}

export interface RegisterContextRequest {
  agent_id: string;
  session_id: string;
  content?: string;
  content_hash?: string;
  trace_id?: string;
  turn_index?: number;
  token_estimate?: number;
  pii_labels?: string[];
  sensitivity?: string;
  harness?: string;
}

export interface RegisterContextResponse {
  ref_id: string;
  content_hash: string;
  session_id: string;
  expires_at: string | null;
  memory_risk_score: number | null;
}

export interface AssertionSummary {
  id: string;
  agent_id: string;
  domain: string | null;
  claim: string;
  claim_hash: string;
  confidence: number;
  trust_score: number;
  decay_class: string;
  verification: string;
  verified_by: string[];
  policy_decision: string | null;
  created_at: string;
  last_verified_at: string | null;
}

export interface MemoryWriteRequest {
  agent_id: string;
  write_type?: string;
  payload?: Record<string, unknown>;
  context_ref_id?: string;
  session_id?: string;
}

export interface MemoryWriteResponse {
  write_id: string;
  decision: string;
  risk_score: number;
  assertion_id: string | null;
  approval_id: string | null;
  message: string;
}

export interface ThreatEntry {
  id: string;
  module: string;
  category: "intrinsic" | "extrinsic";
  threat: string;
  attack_paradigm: string;
  warden_control: string;
  policy_actions: string[];
  audit_events: string[];
  api_endpoints: string[];
  implemented: boolean;
  trustagent_section: string;
}

export interface TaxonomyMatrix {
  source: string;
  source_url: string;
  total_threats: number;
  modules: string[];
  intrinsic: ThreatEntry[];
  extrinsic: ThreatEntry[];
  event_to_threats: Record<string, string[]>;
}

export interface TaxonomyLive extends TaxonomyMatrix {
  event_counts: Record<string, number>;
  threat_activity: Record<string, number>;
}

export interface MemoryStats {
  sessions: number;
  context_refs: number;
  context_refs_with_pii: number;
  active_assertions: number;
  write_requests: number;
  avg_trust_score: number;
  memory_audit_events: number;
  high_risk_sessions: number;
  disputed_assertions: number;
}

export interface EvaluationScenario {
  id: string;
  name: string;
  threat_id: string;
  trustagent_section: string;
  tags: string[];
  step_count: number;
}

export interface EvaluationRun {
  id: string;
  harness: string;
  passed: boolean;
  metrics: Record<string, unknown>;
  scenario_results: unknown[];
  duration_ms: number | null;
  created_at: string | null;
}

export interface ExperimentReport {
  generated_at: string;
  project: string;
  source_survey: string;
  audit: { chain_valid: boolean; event_count: number };
  memory_governance: Record<string, unknown>;
  threat_coverage: {
    total_mapped: number;
    implemented_controls: number;
    coverage_pct: number;
    modules: string[];
  };
  evaluation_run: {
    id: string;
    harness: string;
    passed: boolean;
    metrics: Record<string, unknown>;
    scenario_results: unknown[];
    duration_ms: number | null;
    created_at: string | null;
  } | null;
  threat_event_counts?: Record<string, number>;
}

export interface ContextRef {
  id: string;
  content_hash: string;
  turn_index: number | null;
  pii_labels: string[];
  sensitivity: string | null;
  token_estimate: number | null;
  expires_at: string | null;
  created_at: string | null;
}

export interface ConsolidateResult {
  duplicates_merged: number;
  unique_claims: number;
  agent_id: string;
}

export interface EvaluateRetrievalRequest {
  agent_id: string;
  query: string;
  candidates: Array<{
    trust_score?: number;
    pii_labels?: string[];
    sensitivity?: string | null;
    external_uri?: string | null;
    ref_id?: string | null;
  }>;
}

export interface EvaluateRetrievalResponse {
  query_hash: string;
  candidates: Record<string, unknown>[];
  aggregate_risk: number;
  blocked_count: number;
  approval_required_count: number;
  recommendation: string;
}

export type RunStatus =
  | "pending"
  | "delayed"
  | "queued"
  | "executing"
  | "waiting"
  | "waiting_approval"
  | "completed"
  | "canceled"
  | "failed"
  | "timed_out"
  | "crashed"
  | "expired";

export type StepStatus =
  | "pending"
  | "executing"
  | "waiting_approval"
  | "completed"
  | "failed"
  | "skipped";

export interface TaskStepDefinition {
  name?: string;
  type?: string;
  [key: string]: unknown;
}

export interface TaskDefinition {
  id: string;
  name: string;
  description: string;
  steps: TaskStepDefinition[];
  retry_config: Record<string, unknown>;
  queue_config: Record<string, unknown>;
  handler_type: string;
  webhook_url: string | null;
  active: boolean;
  machine: string;
  max_duration_seconds: number | null;
  ttl_seconds: number | null;
  created_at: string;
}

export interface StepRun {
  id: string;
  run_id: string;
  step_index: number;
  step_name: string;
  action_id: string | null;
  approval_id: string | null;
  status: StepStatus | string;
  input: Record<string, unknown>;
  output: unknown;
  error: string | null;
}

export interface TaskRun {
  id: string;
  task_id: string;
  status: RunStatus | string;
  payload: Record<string, unknown>;
  output: unknown;
  error: string | null;
  attempt: number;
  max_attempts: number;
  idempotency_key: string | null;
  delay_until: string | null;
  tags: string[];
  metadata: Record<string, unknown>;
  trace_id: string | null;
  agent_id: string | null;
  priority: number;
  queue_name: string;
  checkpoint: Record<string, unknown> | null;
  scheduled_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  steps?: StepRun[];
}

export interface Schedule {
  id: string;
  task_id: string;
  cron: string;
  timezone: string;
  payload: Record<string, unknown>;
  active: boolean;
  deduplication_key: string | null;
  next_run_at: string | null;
  last_run_at: string | null;
  created_at: string;
}

export interface QueueStatus {
  name: string;
  depth: number;
  paused: boolean;
  concurrency_limit: number;
  active_runs: number;
  queued_runs: number;
}

export interface TriggerTaskRequest {
  payload?: Record<string, unknown>;
  agent_id?: string;
  idempotency_key?: string;
  delay_seconds?: number;
  tags?: string[];
  metadata?: Record<string, unknown>;
  priority?: number;
}

export interface CreateScheduleRequest {
  task_id: string;
  cron: string;
  timezone?: string;
  payload?: Record<string, unknown>;
  active?: boolean;
  deduplication_key?: string;
}
