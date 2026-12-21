/** Mirrors the backend's standard response envelope (see backend/app/core/responses.py). */
export interface ApiError {
  code: string;
  message: string;
  details?: unknown;
}

export interface ApiResponse<T> {
  success: boolean;
  data: T | null;
  error: ApiError | null;
  meta?: Record<string, unknown>;
}

export type Gender = 'male' | 'female';
export type ProfileCreator =
  | 'self'
  | 'parent'
  | 'sibling'
  | 'relative'
  | 'guardian';

export interface User {
  id: string;
  phone: string | null;
  email: string | null;
  status: string;
  roles: string[];
  date_of_birth: string | null;
  gender: Gender | null;
  profile_created_by: ProfileCreator | null;
  created_at: string;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  user: User;
}

export interface OtpChallenge {
  challenge_id: string;
  purpose: 'register' | 'login' | 'reset_password';
  expires_in: number;
  resend_in: number;
}

export interface RegistrationDetails {
  date_of_birth: string;
  gender: Gender;
  profile_created_by: ProfileCreator;
  accept_terms: boolean;
  accept_privacy: boolean;
}
