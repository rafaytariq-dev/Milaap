/** Mirror `Role`, `CurrentUser` and `LoginResult` in backend/app/models/enums.py and schemas/auth.py. */
export type Role = 'admin' | 'coordinator' | 'volunteer';

export const ROLE_LABELS: Record<Role, string> = {
  admin: 'Admin',
  coordinator: 'Coordinator',
  volunteer: 'Volunteer',
};

export interface CurrentUser {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  camp_id: string | null;
}

export interface LoginResult {
  access_token: string;
  token_type: 'bearer';
  expires_in: number;
  user: CurrentUser;
}
