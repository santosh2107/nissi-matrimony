import { apiClient, authClient, setAccessToken } from './client';
import type { ApiResponse } from './types';

export interface StaffUser {
  id: string;
  email: string;
  roles: string[];
}

interface StaffSession {
  access_token: string;
  user: StaffUser;
}

let pendingRefresh: Promise<StaffUser> | null = null;

function open(session: StaffSession): StaffUser {
  setAccessToken(session.access_token);
  return session.user;
}

export async function staffLogin(
  identifier: string,
  password: string,
): Promise<StaffUser> {
  const response = await authClient.post<ApiResponse<StaffSession>>(
    '/auth/staff/login',
    { identifier, password },
  );
  return open(response.data.data!);
}

/**
 * Renews the session from the HttpOnly cookie. Refresh tokens are single-use,
 * so concurrent callers share one request.
 */
export function staffRefresh(): Promise<StaffUser> {
  pendingRefresh ??= authClient
    .post<ApiResponse<StaffSession>>('/auth/staff/refresh')
    .then(response => open(response.data.data!))
    .finally(() => {
      pendingRefresh = null;
    });
  return pendingRefresh;
}

export async function staffLogout(): Promise<void> {
  await apiClient.post('/auth/logout', {}, { withCredentials: true });
  setAccessToken(null);
}
