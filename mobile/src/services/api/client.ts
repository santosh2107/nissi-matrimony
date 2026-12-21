import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { API_BASE_URL } from './config';
import { getAccessToken, refreshSession } from './session';
import { ApiError, ApiResponse } from './types';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use(config => {
  const token = getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

type RetriableConfig = InternalAxiosRequestConfig & { isRetry?: boolean };

/** When an access token has expired, refresh once and repeat the request. */
apiClient.interceptors.response.use(undefined, async (error: AxiosError) => {
  const config = error.config as RetriableConfig | undefined;
  const wasAuthenticated = !!config?.headers?.Authorization;
  if (
    error.response?.status !== 401 ||
    !config ||
    config.isRetry ||
    !wasAuthenticated
  ) {
    throw error;
  }
  const tokens = await refreshSession();
  if (!tokens) {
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
      message: axiosError.response
        ? axiosError.message
        : 'Unable to connect. Check your internet connection and try again',
    };
  }
  return {
    code: 'UNKNOWN_ERROR',
    message: error instanceof Error ? error.message : 'Unknown error',
  };
}

export interface FormErrors {
  /** Shown for the form as a whole. */
  message?: string;
  /** Keyed by the API's field name. */
  fields: Record<string, string>;
}

/** Turns an API failure into messages a form can place next to its fields. */
export function toFormErrors(error: unknown): FormErrors {
  const { code, message, details } = normalizeApiError(error);

  if (code === 'VALIDATION_ERROR' && Array.isArray(details)) {
    const fields: Record<string, string> = {};
    let general: string | undefined;
    details.forEach((item: { loc: (string | number)[]; msg: string }) => {
      const text = item.msg.replace(/^Value error, /, '');
      const field = item.loc[item.loc.length - 1];
      // A rule spanning several fields is reported against the body itself.
      if (item.loc.length < 2 || field === 'registration') {
        general = text;
      } else {
        fields[String(field)] = text;
      }
    });
    return { message: general, fields };
  }

  if (code === 'RATE_LIMITED') {
    const seconds = (details as { retry_after?: number })?.retry_after ?? 60;
    const wait =
      seconds < 60
        ? `${seconds} seconds`
        : `${Math.ceil(seconds / 60)} minute${seconds > 60 ? 's' : ''}`;
    return { message: `Too many attempts. Try again in ${wait}`, fields: {} };
  }

  return { message, fields: {} };
}
