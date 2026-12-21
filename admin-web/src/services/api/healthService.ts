import { apiClient } from './client';
import type { ApiResponse } from './types';

export interface HealthStatus {
  database: 'up' | 'down';
  cache: 'up' | 'down';
}

export async function fetchHealth(): Promise<ApiResponse<HealthStatus>> {
  const response = await apiClient.get<ApiResponse<HealthStatus>>('/health');
  return response.data;
}
