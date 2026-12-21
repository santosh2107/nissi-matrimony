import axios, { AxiosError } from 'axios';
import { API_BASE_URL } from './config';
import { ApiError, ApiResponse } from './types';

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
