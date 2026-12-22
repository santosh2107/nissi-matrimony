import { apiClient } from './client';
import type { ApiResponse } from './types';

/** Mirrors backend/app/modules/verification/schemas.py (staff responses). */
export type VerificationStatus = 'pending' | 'approved' | 'rejected';

export interface VerificationMember {
  user_id: string;
  profile_id: string | null;
  full_name: string | null;
  phone_verified: boolean;
  email_verified: boolean;
  status: string;
}

export interface VerificationQueueItem {
  id: string;
  document_type: string;
  status: VerificationStatus;
  submitted_at: string;
  member: VerificationMember;
  assigned_to_me: boolean;
  assigned: boolean;
}

export interface DocumentLink {
  id: string;
  side: 'front' | 'back';
  content_type: string;
  /** Signed for this staff member; it stops working after a short time. */
  url: string;
}

export interface VerificationReview extends VerificationQueueItem {
  rejection_reason: string | null;
  reviewed_at: string | null;
  documents: DocumentLink[];
  documents_purged_at: string | null;
  previous_requests: {
    id: string;
    document_type: string;
    status: VerificationStatus;
    rejection_reason: string | null;
    submitted_at: string;
  }[];
}

export interface Page<T> {
  items: T[];
  page: number;
  pageSize: number;
  total: number;
}

export async function fetchVerificationQueue(
  status: VerificationStatus,
  page: number,
  pageSize = 20,
): Promise<Page<VerificationQueueItem>> {
  const response = await apiClient.get<ApiResponse<VerificationQueueItem[]>>(
    '/admin/verification',
    { params: { status, page, page_size: pageSize } },
  );
  const meta = response.data.meta as { total: number };
  return { items: response.data.data ?? [], page, pageSize, total: meta.total };
}

export async function fetchVerification(id: string): Promise<VerificationReview> {
  const response = await apiClient.get<ApiResponse<VerificationReview>>(
    `/admin/verification/${id}`,
  );
  return response.data.data!;
}

async function decide(id: string, action: string, body?: object) {
  const response = await apiClient.post<ApiResponse<VerificationReview>>(
    `/admin/verification/${id}/${action}`,
    body,
  );
  return response.data.data!;
}

export const assignVerification = (id: string) => decide(id, 'assign');
export const approveVerification = (id: string) => decide(id, 'approve');
export const rejectVerification = (id: string, reason: string) =>
  decide(id, 'reject', { reason });
