import { API_BASE_URL, apiClient } from './client';
import type { ApiResponse } from './types';

/** Mirrors backend/app/modules/profiles/schemas.py (review responses). */
export type ProfileStatus =
  | 'draft'
  | 'pending_approval'
  | 'approved'
  | 'rejected';

export interface ReviewQueueItem {
  id: string;
  profile_id: string;
  status: ProfileStatus;
  full_name: string | null;
  age: number | null;
  gender: 'male' | 'female' | null;
  city: string | null;
  thumbnail_url: string | null;
  submitted_at: string | null;
}

export interface ReviewQueuePage {
  items: ReviewQueueItem[];
  page: number;
  pageSize: number;
  total: number;
}

export interface ReviewPhoto {
  id: string;
  is_primary: boolean;
  status: 'pending' | 'approved';
  width: number;
  height: number;
  url: string;
}

export interface StatusChange {
  from_status: ProfileStatus | null;
  to_status: ProfileStatus;
  reason: string | null;
  created_at: string;
}

type Section = Record<string, string | number | string[] | null>;

export interface ReviewProfile {
  id: string;
  profile_id: string;
  status: ProfileStatus;
  rejection_reason: string | null;
  completion: number;
  full_name: string | null;
  age: number | null;
  gender: 'male' | 'female' | null;
  profile_created_by: string | null;
  marital_status: string | null;
  height_cm: number | null;
  mother_tongue: string | null;
  religion: string | null;
  community: string | null;
  country: string | null;
  state: string | null;
  city: string | null;
  about_me: string | null;
  education: Section;
  profession: Section;
  family: Section;
  lifestyle: Section;
  photos: ReviewPhoto[];
  submitted_at: string | null;
  status_history: StatusChange[];
}

export async function fetchReviewQueue(
  status: ProfileStatus,
  page: number,
  pageSize = 20,
): Promise<ReviewQueuePage> {
  const response = await apiClient.get<ApiResponse<ReviewQueueItem[]>>(
    '/admin/profiles',
    { params: { status, page, page_size: pageSize } },
  );
  const meta = response.data.meta as { total: number };
  return { items: response.data.data ?? [], page, pageSize, total: meta.total };
}

export async function fetchReviewProfile(id: string): Promise<ReviewProfile> {
  const response = await apiClient.get<ApiResponse<ReviewProfile>>(
    `/admin/profiles/${id}`,
  );
  return response.data.data!;
}

export async function approveProfile(id: string): Promise<ReviewProfile> {
  const response = await apiClient.post<ApiResponse<ReviewProfile>>(
    `/admin/profiles/${id}/approve`,
  );
  return response.data.data!;
}

export async function rejectProfile(
  id: string,
  reason: string,
): Promise<ReviewProfile> {
  const response = await apiClient.post<ApiResponse<ReviewProfile>>(
    `/admin/profiles/${id}/reject`,
    { reason },
  );
  return response.data.data!;
}

/** Photo links from the API are short-lived and relative to its base URL. */
export function mediaUrl(path: string): string {
  return `${API_BASE_URL}${path}`;
}
