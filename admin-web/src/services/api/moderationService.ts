import { apiClient } from './client';
import type { ApiResponse } from './types';
import type { Page } from './verificationReviewService';

/** Mirrors backend/app/modules/moderation/schemas.py. */
export type ReportKind = 'profile' | 'conversation';
export type ReportStatus = 'open' | 'resolved' | 'dismissed';
export type ReportResolution = 'dismiss' | 'no_action' | 'warn' | 'suspend';

export interface MemberRef {
  user_id: string;
  profile_id: string | null;
  full_name: string | null;
  status: string;
}

export interface ReportQueueItem {
  id: string;
  kind: ReportKind;
  category: { code: string; label: string };
  details: string | null;
  status: ReportStatus;
  created_at: string;
  reporter: MemberRef;
  reported: MemberRef;
  assigned: boolean;
  assigned_to_me: boolean;
  open_reporters: number;
  flagged: boolean;
}

export interface ModerationAction {
  id: string;
  action: 'warn' | 'suspend' | 'reinstate';
  reason: string;
  report_kind: ReportKind | null;
  report_id: string | null;
  actor_user_id: string;
  created_at: string;
}

export interface ReportDetail extends ReportQueueItem {
  conversation_id: string | null;
  resolution: ReportResolution | null;
  resolution_note: string | null;
  handled_at: string | null;
  member_history: ModerationAction[];
}

export interface ReportedMessage {
  seq: number;
  from_reporter: boolean;
  kind: string;
  body: string | null;
  has_attachment: boolean;
  created_at: string;
}

export interface AuditEntry {
  id: string;
  actor_user_id: string | null;
  action: string;
  target_type: string;
  target_id: string;
  details: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
}

async function paged<T>(path: string, params: object, page: number, pageSize: number) {
  const response = await apiClient.get<ApiResponse<T[]>>(path, {
    params: { ...params, page, page_size: pageSize },
  });
  const meta = response.data.meta as { total: number };
  return { items: response.data.data ?? [], page, pageSize, total: meta.total } as Page<T>;
}

export const fetchReportQueue = (
  kind: ReportKind,
  status: ReportStatus,
  page: number,
  pageSize = 20,
) => paged<ReportQueueItem>('/admin/reports', { kind, status }, page, pageSize);

export async function fetchReport(kind: ReportKind, id: string) {
  const response = await apiClient.get<ApiResponse<ReportDetail>>(
    `/admin/reports/${kind}/${id}`,
  );
  return response.data.data!;
}

export async function assignReport(kind: ReportKind, id: string) {
  const response = await apiClient.post<ApiResponse<ReportDetail>>(
    `/admin/reports/${kind}/${id}/assign`,
  );
  return response.data.data!;
}

export async function resolveReport(
  kind: ReportKind,
  id: string,
  resolution: ReportResolution,
  note: string,
) {
  const response = await apiClient.post<ApiResponse<ReportDetail>>(
    `/admin/reports/${kind}/${id}/resolve`,
    { resolution, note },
  );
  return response.data.data!;
}

/** Each read is written to the audit log. */
export async function fetchReportedMessages(id: string) {
  const response = await apiClient.get<ApiResponse<ReportedMessage[]>>(
    `/admin/reports/conversation/${id}/messages`,
  );
  return response.data.data ?? [];
}

export async function reinstateMember(userId: string, reason: string) {
  await apiClient.post(`/admin/members/${userId}/reinstate`, { reason });
}

export const fetchAuditLog = (
  filters: { action?: string; target_id?: string },
  page: number,
  pageSize = 50,
) => {
  const params = Object.fromEntries(
    Object.entries(filters).filter(([, value]) => value),
  );
  return paged<AuditEntry>('/admin/audit-logs', params, page, pageSize);
};
