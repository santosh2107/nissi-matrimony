import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios';
import { staffRefresh } from './authService';
import type { ApiError, ApiResponse } from './types';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

const defaults = {
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
};

export const apiClient = axios.create(defaults);

/** For sign-in and refresh, which use the HttpOnly cookie and never retry. */
export const authClient = axios.create({ ...defaults, withCredentials: true });

// Kept in memory only: anything in localStorage is readable by injected scripts.
let accessToken: string | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

apiClient.interceptors.request.use(config => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  return config;
});

type RetriableConfig = InternalAxiosRequestConfig & { isRetry?: boolean };

/** When an access token has expired, refresh once and repeat the request. */
apiClient.interceptors.response.use(undefined, async (error: AxiosError) => {
  const config = error.config as RetriableConfig | undefined;
  if (
    error.response?.status !== 401 ||
    !config?.headers?.Authorization ||
    config.isRetry
  ) {
    throw error;
  }
  try {
    await staffRefresh();
  } catch {
    throw error;
  }
  config.isRetry = true;
  return apiClient.request(config);
});

/** Normalizes any axios failure into the backend's error envelope shape. */
export function normalizeApiError(error: unknown): ApiError {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<ApiResponse<never>>;
    const envelope = axiosError.response?.data;
    if (envelope?.error) {
      return envelope.error;
    }
    return {
      code: axiosError.code ?? 'NETWORK_ERROR',
      message: axiosError.message,
    };
  }
  return {
    code: 'UNKNOWN_ERROR',
    message: error instanceof Error ? error.message : 'Unknown error',
  };
}
