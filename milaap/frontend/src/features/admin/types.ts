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

export interface UserFilters {
  role?: Role;
  camp_id?: string;
  q?: string;
  page?: number;
  page_size?: number;
}
