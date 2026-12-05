export type VerificationResult = 'pending' | 'match' | 'partial' | 'no_match' | 'expired';
export type ApprovalDecision = 'approved' | 'rejected' | 'more_info';
export type ReunificationStatus = 'scheduled' | 'completed' | 'cancelled' | 'no_show';

export interface ApprovalQueueItem {
  id: string;
  case_id: string;
  case_no: string;
  reported_name: string | null;
  reported_age: number | null;
  found_person_id: string;
  found_person_ref_no: string;
  found_person_name: string | null;
  camp_id: string;
  camp_name: string;
  score: number;
  verification_grade: VerificationResult | null;
  verification_summary: string | null;
  needs_second_approval: boolean;
  approvals_count: number;
  waiting_since: string;
}

export interface VerificationTimelineItem {
  id: string;
  match_candidate_id: string;
  private_fact_id: string;
  topic: string;
  question_text: string;
  reply_text: string | null;
  claimed_value: string | null;
  result: VerificationResult;
  asked_at: string;
  graded_at: string | null;
  expires_at: string;
}

export interface ApprovalRecord {
  id: string;
  decided_by: string;
  decided_by_name: string;
  decision: ApprovalDecision;
  note: string | null;
  meet_at: string | null;
  created_at: string;
}

export interface ReunificationSummary {
  id: string;
  match_candidate_id: string;
  case_id: string;
  case_no: string;
  case_name: string | null;
  found_person_id: string;
  found_person_ref_no: string;
  found_person_name: string | null;
  camp_id: string;
  camp_name: string;
  meet_at: string;
  failed_code_attempts: number;
  status: ReunificationStatus;
  completed_at: string | null;
}

export interface MatchCard {
  id: string;
  status: 'proposed' | 'verifying' | 'verified' | 'rejected' | 'approved' | 'superseded';
  score: number;
  factors: Record<string, { score: number; weight: number; reason: string }>;
  case: {
    id: string;
    case_no: string;
    status: string;
    source: string;
    name: string | null;
    age_years: number | null;
    sex: string;
    origin_village: string | null;
    origin_district: string | null;
    last_seen_place: string | null;
    clothing: string | null;
    marks: string | null;
    phone_masked: string;
  };
  found_person: {
    id: string;
    ref_no: string;
    name: string | null;
    approx_age: number | null;
    age_is_estimate: boolean;
    sex: string;
    camp_id: string;
    camp_name: string;
    stated_village: string | null;
    stated_district: string | null;
    clothing: string | null;
    marks: string | null;
    status: string;
  };
  verifications: VerificationTimelineItem[];
  remaining_facts_count: number;
  needs_second_approval: boolean;
  approvals: ApprovalRecord[];
  runs: Array<{
    id: string;
    agent: 'intake' | 'verification';
    trigger: string;
    status: string;
    started_at: string;
    finished_at: string | null;
  }>;
  reunification: ReunificationSummary | null;
}

export interface MatchDecisionInput {
  decision: ApprovalDecision;
  note?: string;
  meet_at?: string;
}

export interface MatchDecisionOut {
  candidate_id: string;
  candidate_status: string;
  case_status: string;
  awaiting_second_approval: boolean;
  approvals_count: number;
  reunification_id: string | null;
}

export interface ReunificationActionOut {
  id: string;
  status: ReunificationStatus;
  failed_code_attempts: number;
  completed_at: string | null;
}
