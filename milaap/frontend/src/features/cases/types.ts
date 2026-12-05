export type CaseStatus =
  | 'received'
  | 'needs_info'
  | 'searching'
  | 'no_match_watching'
  | 'candidate_found'
  | 'verifying'
  | 'awaiting_approval'
  | 'reunification_sent'
  | 'reunited'
  | 'escalated'
  | 'closed';
export type CaseSource = 'sms' | 'desk';
export type Sex = 'male' | 'female' | 'unknown';

export interface CaseSummary {
  id: string;
  case_no: string;
  name: string | null;
  age_years: number | null;
  origin: string | null;
  source: CaseSource;
  status: CaseStatus;
  phone_masked: string;
  updated_at: string;
}
export interface Message {
  id: string;
  direction: 'in' | 'out';
  body: string;
  purpose: string;
  status: 'received' | 'queued' | 'sent' | 'delivered' | 'failed';
  channel: 'gateway' | 'test';
  error: string | null;
  created_at: string;
}
export interface CaseDetail extends CaseSummary {
  sex: Sex;
  origin_village: string | null;
  origin_district: string | null;
  last_seen_place: string | null;
  last_seen_at: string | null;
  clothing: string | null;
  marks: string | null;
  raw_text: string | null;
  opted_out: boolean;
  closed_reason: string | null;
  messages: Message[];
}
export interface CaseInput {
  phone: string;
  name?: string;
  age_years?: number;
  sex: Sex;
  origin_village?: string;
  origin_district?: string;
  last_seen_place?: string;
  last_seen_at?: string;
  clothing?: string;
  marks?: string;
  notes?: string;
}
export interface CaseFilters {
  page?: number;
  page_size?: number;
  q?: string;
  status?: string;
  source?: string;
}
export interface SummaryCounts {
  by_status: Record<string, number>;
  created_today: number;
}

export type AgentName = 'intake' | 'verification';
export type AgentRunStatus = 'running' | 'succeeded' | 'escalated' | 'failed' | 'fallback';
export type AgentStepKind =
  'plan' | 'model_output' | 'tool_call' | 'tool_result' | 'guard' | 'error' | 'fallback';
export type MatchStatus =
  'proposed' | 'verifying' | 'verified' | 'rejected' | 'approved' | 'superseded';

export interface AgentStep {
  id: string;
  seq: number;
  kind: AgentStepKind;
  name: string;
  payload: Record<string, unknown>;
  duration_ms: number | null;
  created_at: string;
}

export interface AgentRun {
  id: string;
  agent: AgentName;
  missing_report_id: string;
  trigger: string;
  status: AgentRunStatus;
  provider: string | null;
  model: string | null;
  tokens_in: number;
  tokens_out: number;
  started_at: string;
  finished_at: string | null;
  error: string | null;
  step_count: number;
}

export interface AgentRunDetail extends AgentRun {
  steps: AgentStep[];
}

export interface FactorScore {
  score: number;
  weight: number;
  reason: string;
}

export interface CandidateFoundPerson {
  id: string;
  ref_no: string;
  name: string | null;
  approx_age: number | null;
  age_is_estimate: boolean;
  sex: Sex;
  camp_id: string;
  camp_name: string;
  clothing: string | null;
  marks: string | null;
  status: 'in_care' | 'reunited' | 'transferred';
}

export interface MatchCandidate {
  id: string;
  found_person_id: string;
  score: number;
  factors: Record<string, FactorScore>;
  status: MatchStatus;
  created_at: string;
  updated_at: string;
  found_person: CandidateFoundPerson;
}

export interface EnqueuedJob {
  job_id: string;
  type: string;
}
