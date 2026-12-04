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
