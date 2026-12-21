import axios, { AxiosError } from 'axios';
import type { ApiError, ApiResponse } from './types';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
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
