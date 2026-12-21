import axios from 'axios';
import { refreshTokenStore } from '../storage/refreshTokenStore';
import { API_BASE_URL } from './config';
import { ApiResponse, AuthTokens } from './types';

let accessToken: string | null = null;
let pendingRefresh: Promise<AuthTokens | null> | null = null;
let onSessionEnded: (() => void) | null = null;

export function getAccessToken(): string | null {
  return accessToken;
}

/** Called when the server ends the session, for example after a suspension. */
export function setSessionEndedListener(listener: (() => void) | null) {
  onSessionEnded = listener;
}

export async function startSession(tokens: AuthTokens): Promise<void> {
  accessToken = tokens.access_token;
  await refreshTokenStore.save(tokens.refresh_token);
}

export async function clearSession(): Promise<void> {
  accessToken = null;
  await refreshTokenStore.clear();
}

/**
 * Exchanges the stored refresh token for new tokens.
 *
 * Resolves to null when there is no session or the server refused it, and
 * rejects on a network failure, so being offline never signs the member out.
 * Refresh tokens are single-use, so concurrent callers share one request.
 */
export function refreshSession(): Promise<AuthTokens | null> {
  if (!pendingRefresh) {
    pendingRefresh = requestNewTokens().finally(() => {
      pendingRefresh = null;
    });
  }
  return pendingRefresh;
}

async function requestNewTokens(): Promise<AuthTokens | null> {
  const refreshToken = await refreshTokenStore.load();
  if (!refreshToken) {
    return null;
  }
  try {
    // Plain axios: apiClient's own 401 handling would call back into here.
    const response = await axios.post<ApiResponse<AuthTokens>>(
      `${API_BASE_URL}/auth/refresh`,
      { refresh_token: refreshToken },
      { timeout: 15000 },
    );
    const tokens = response.data.data!;
    await startSession(tokens);
    return tokens;
  } catch (error) {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      await clearSession();
      onSessionEnded?.();
      return null;
    }
    throw error;
  }
}
