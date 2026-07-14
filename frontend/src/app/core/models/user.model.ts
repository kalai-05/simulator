export type UserRole = 'admin' | 'researcher' | 'viewer';

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface UserCreate {
  email: string;
  password: string;
  full_name?: string | null;
}

export interface UserUpdate {
  full_name?: string | null;
  role?: UserRole;
  is_active?: boolean;
}

export interface Token {
  access_token: string;
  refresh_token: string;
  token_type: string;
}
