/** Mirrors backend/app/schemas/registry.py. Fact answers are sent, never received. */

export type FoundStatus = 'in_care' | 'reunited' | 'transferred';
export type Sex = 'male' | 'female' | 'unknown';

export interface FoundPersonSummary {
  id: string;
  ref_no: string;
  name: string | null;
  approx_age: number | null;
  age_is_estimate: boolean;
  sex: Sex;
  is_minor: boolean;
  status: FoundStatus;
  camp_id: string;
  camp_name: string;
  created_at: string;
}

/** A private fact as the API returns it: the topic only. */
export interface Fact {
  id: string;
  topic: string;
  created_at: string;
}

export interface FoundPerson extends FoundPersonSummary {
  stated_village: string | null;
  stated_district: string | null;
  clothing: string | null;
  marks: string | null;
  notes: string | null;
  expires_at: string | null;
  updated_at: string;
  registered_by: string;
  registered_by_name: string;
  facts: Fact[];
}

export interface FactInput {
  topic: string;
  answer: string;
}

export interface PersonFieldsInput {
  name: string | null;
  approx_age: number | null;
  age_is_estimate: boolean;
  sex: Sex;
  /** Only used by the server when `approx_age` is null. */
  is_minor: boolean;
  stated_village: string | null;
  stated_district: string | null;
  clothing: string | null;
  marks: string | null;
  notes: string | null;
}

export interface FoundPersonCreate extends PersonFieldsInput {
  /** Required for admins and coordinators; ignored for volunteers. */
  camp_id?: string;
  facts: FactInput[];
}

export type FoundPersonUpdate = Partial<PersonFieldsInput>;

export interface StatusChange {
  status: Exclude<FoundStatus, 'in_care'>;
  note: string;
}

export interface FactDeleted {
  id: string;
}

export interface FoundPersonFilters {
  q?: string;
  camp_id?: string;
  status?: FoundStatus;
  is_minor?: boolean;
  min_age?: number;
  max_age?: number;
  page?: number;
  page_size?: number;
}
