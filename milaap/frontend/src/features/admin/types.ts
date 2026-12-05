/** Mirrors CampOut (backend/app/schemas/camps.py) and the user schemas in registry.py. */
import type { Role } from '../../auth/types';

export interface Camp {
  id: string;
  name: string;
  district: string;
  address_text: string | null;
  created_at: string;
  updated_at: string;
}

export interface CampInput {
  name: string;
  district: string;
  address_text: string | null;
}

export interface StaffUser {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  camp_id: string | null;
  camp_name: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface UserCreateInput {
  email: string;
  full_name: string;
  role: Role;
  camp_id: string | null;
  password: string;
}

export interface UserUpdateInput {
  full_name?: string;
  role?: Role;
  camp_id?: string | null;
  is_active?: boolean;
}

export interface DeadJob {
  id: string;
  type: string;
  attempts: number;
  last_error: string | null;
  created_at: string;
}

export interface AdminSystem {
  jobs_by_status: Record<string, number>;
  jobs_by_type: Record<string, number>;
  dead_jobs: DeadJob[];
  agent_activity_today: {
    runs_by_agent_status: Record<string, Record<string, number>>;
    fallback_count: number;
    median_duration_ms: number | null;
    tokens_today: number;
    daily_token_budget: number;
    circuit_open: boolean;
    circuit_reason: string | null;
  };
  privacy_purge: {
    last_run_at: string | null;
    last_counts: Record<string, number> | null;
  };
  scripted_mode: boolean;
}

export interface HealthWithWorker {
  status: 'ok' | 'degraded';
  version: string;
  environment: string;
  database: { ok: boolean; latency_ms: number | null; error: string | null };
  llm: {
    provider: string;
    model: string | null;
    configured: boolean;
    fallback_model: string;
    reachable: boolean | null;
  };
  sms_gateway: { configured: boolean; test_page_enabled: boolean };
  worker: {
    enabled: boolean;
    last_heartbeat: string | null;
    queued: number;
    running: number;
    dead: number;
  };
}

export interface UserFilters {
  role?: Role;
  camp_id?: string;
  q?: string;
  page?: number;
  page_size?: number;
}
