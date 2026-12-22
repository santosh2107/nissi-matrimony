import { apiClient } from './client';
import type { ApiResponse } from './types';
import type { Page } from './verificationReviewService';

/** Mirrors backend/app/modules/admin, content, platform and notification campaign schemas. */

const data = <T>(response: { data: ApiResponse<T> }) => response.data.data as T;

async function paged<T>(path: string, params: object, page: number, pageSize: number) {
  const response = await apiClient.get<ApiResponse<T[]>>(path, {
    params: { ...params, page, page_size: pageSize },
  });
  const meta = response.data.meta as { total: number };
  return { items: response.data.data ?? [], page, pageSize, total: meta.total } as Page<T>;
}

// --- Dashboard ----------------------------------------------------------------------------

export interface AdminDashboard {
  window_days: number;
  members: { total: number; active: number; new: number; premium: number };
  profiles: { approved: number; pending: number };
  pending_verifications: number | null;
  open_reports: number | null;
  revenue: {
    currency: string;
    recent_paise: number;
    total_paise: number;
    refunded_paise: number;
  } | null;
  permissions: string[];
}

export const fetchAdminDashboard = async () =>
  data(await apiClient.get<ApiResponse<AdminDashboard>>('/admin/dashboard'));

// --- Accounts -----------------------------------------------------------------------------

export type AccountStatus = 'active' | 'suspended' | 'deletion_requested';

export interface AdminUser {
  id: string;
  email: string | null;
  phone: string | null;
  status: AccountStatus;
  roles: string[];
  gender: string | null;
  profile_id: string | null;
  full_name: string | null;
  profile_status: string | null;
  premium: boolean;
  id_verified: boolean;
  last_active_at: string | null;
  created_at: string;
}

export interface AdminUserDetail extends AdminUser {
  profile_uuid: string | null;
  plan_name: string | null;
  plan_ends_at: string | null;
  open_reports_against: number;
  payments: number;
}

export interface UserFilters {
  q?: string;
  status?: AccountStatus | '';
  kind?: 'member' | 'staff' | '';
}

export const fetchUsers = (filters: UserFilters, page: number, pageSize = 20) =>
  paged<AdminUser>(
    '/admin/users',
    Object.fromEntries(Object.entries(filters).filter(([, value]) => value)),
    page,
    pageSize,
  );

export const fetchUser = async (id: string) =>
  data(await apiClient.get<ApiResponse<AdminUserDetail>>(`/admin/users/${id}`));

export type MemberAction = 'warn' | 'suspend' | 'reinstate';

/** Recorded in the member's moderation history and the audit log. */
export async function moderateMember(userId: string, action: MemberAction, reason: string) {
  await apiClient.post(`/admin/members/${userId}/${action}`, { reason });
}

// --- Staff --------------------------------------------------------------------------------

export interface StaffAccount {
  id: string;
  email: string | null;
  roles: string[];
  status: AccountStatus;
  last_active_at: string | null;
  created_at: string;
}

export const fetchStaff = async () =>
  data(await apiClient.get<ApiResponse<StaffAccount[]>>('/admin/staff'));

export const createStaff = async (input: { email: string; password: string; roles: string[] }) =>
  data(await apiClient.post<ApiResponse<StaffAccount>>('/admin/staff', input));

export const setStaffRoles = async (id: string, roles: string[]) =>
  data(await apiClient.put<ApiResponse<StaffAccount>>(`/admin/staff/${id}/roles`, { roles }));

export const setStaffActive = async (id: string, active: boolean, reason: string) =>
  data(
    await apiClient.post<ApiResponse<StaffAccount>>(
      `/admin/staff/${id}/${active ? 'activate' : 'deactivate'}`,
      { reason },
    ),
  );

// --- Exports ------------------------------------------------------------------------------

export type ExportKind = 'members' | 'payments' | 'reports' | 'audit';

/** Downloads a CSV file; the server checks the permission and audits every export. */
export async function downloadExport(
  kind: ExportKind,
  range: { since?: string; until?: string },
): Promise<{ blob: Blob; filename: string }> {
  const params = Object.fromEntries(Object.entries(range).filter(([, value]) => value));
  try {
    const response = await apiClient.get<Blob>(`/admin/exports/${kind}`, {
      params,
      responseType: 'blob',
    });
    const disposition = String(response.headers['content-disposition'] ?? '');
    const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? `${kind}.csv`;
    return { blob: response.data, filename };
  } catch (error) {
    // An error comes back as a blob too; read the envelope out of it.
    const body = (error as { response?: { data?: unknown } }).response?.data;
    if (body instanceof Blob) {
      try {
        const envelope = JSON.parse(await body.text());
        (error as { response: { data: unknown } }).response.data = envelope;
      } catch {
        // Not JSON: keep the original error.
      }
    }
    throw error;
  }
}

// --- Settings -----------------------------------------------------------------------------

export interface PlatformSetting {
  key: string;
  group: string;
  label: string;
  type: 'int' | 'bool' | 'str';
  value: number | boolean | string;
  default: number | boolean | string;
  minimum: number | null;
  maximum: number | null;
  max_length: number | null;
  changed: boolean;
  public: boolean;
}

export const fetchSettings = async () =>
  data(await apiClient.get<ApiResponse<PlatformSetting[]>>('/admin/settings'));

export const updateSettings = async (values: Record<string, unknown>) =>
  data(await apiClient.patch<ApiResponse<PlatformSetting[]>>('/admin/settings', { values }));

// --- Banners ------------------------------------------------------------------------------

export type BannerAudience = 'all' | 'free' | 'premium';
export type BannerTone = 'info' | 'promo';

export interface BannerInput {
  title: string;
  body: string;
  link: string | null;
  link_label: string | null;
  audience: BannerAudience;
  tone: BannerTone;
  starts_at: string;
  ends_at: string | null;
  is_active: boolean;
  sort_order: number;
}

export interface AdminBanner extends BannerInput {
  id: string;
  placement: 'home';
  state: 'live' | 'scheduled' | 'ended' | 'off';
  updated_at: string;
}

export const fetchBanners = async () =>
  data(await apiClient.get<ApiResponse<AdminBanner[]>>('/admin/banners'));

export const createBanner = async (input: BannerInput) =>
  data(await apiClient.post<ApiResponse<AdminBanner>>('/admin/banners', input));

export const updateBanner = async (id: string, input: BannerInput) =>
  data(await apiClient.put<ApiResponse<AdminBanner>>(`/admin/banners/${id}`, input));

export const deleteBanner = async (id: string) => {
  await apiClient.delete(`/admin/banners/${id}`);
};

// --- Pages --------------------------------------------------------------------------------

export type PageSlug = 'about' | 'faq' | 'terms' | 'privacy' | 'contact';

export interface AdminPage {
  slug: PageSlug;
  title: string;
  body: string;
  version: number;
  is_published: boolean;
  updated_at: string;
}

export const fetchPages = async () =>
  data(await apiClient.get<ApiResponse<AdminPage[]>>('/admin/pages'));

export const savePage = async (
  slug: PageSlug,
  input: { title: string; body: string; is_published: boolean },
) => data(await apiClient.put<ApiResponse<AdminPage>>(`/admin/pages/${slug}`, input));

// --- Master data --------------------------------------------------------------------------

export type MasterCategory =
  | 'education'
  | 'profession'
  | 'religion'
  | 'mother_tongue'
  | 'state'
  | 'city';

export interface MasterItem {
  id: string;
  category: MasterCategory;
  label: string;
  parent_id: string | null;
  sort_order: number;
  is_active: boolean;
}

export const fetchMasterData = async (category: MasterCategory, parentId?: string) =>
  data(
    await apiClient.get<ApiResponse<MasterItem[]>>('/admin/master-data', {
      params: { category, ...(parentId ? { parent_id: parentId } : {}) },
    }),
  );

export const createMasterItem = async (input: {
  category: MasterCategory;
  label: string;
  parent_id?: string | null;
  sort_order?: number;
}) => data(await apiClient.post<ApiResponse<MasterItem>>('/admin/master-data', input));

export const updateMasterItem = async (
  id: string,
  input: { label?: string; sort_order?: number; is_active?: boolean },
) => data(await apiClient.patch<ApiResponse<MasterItem>>(`/admin/master-data/${id}`, input));

// --- Campaigns and wording ----------------------------------------------------------------

export interface Segment {
  gender: 'male' | 'female' | null;
  membership: 'any' | 'free' | 'premium';
  active_within_days: number | null;
  states: string[];
}

export interface Campaign {
  id: string;
  title: string;
  body: string;
  link: string;
  segment: Segment;
  status: 'scheduled' | 'sending' | 'sent' | 'cancelled';
  scheduled_at: string;
  recipients: number;
  created_by_user_id: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export const fetchCampaigns = (page: number, pageSize = 20) =>
  paged<Campaign>('/admin/campaigns', {}, page, pageSize);

export const campaignAudience = async (segment: Segment) =>
  data(await apiClient.post<ApiResponse<{ members: number }>>('/admin/campaigns/audience', segment))
    .members;

export const createCampaign = async (input: {
  title: string;
  body: string;
  link: string;
  segment: Segment;
  scheduled_at: string | null;
}) => data(await apiClient.post<ApiResponse<Campaign>>('/admin/campaigns', input));

export const cancelCampaign = async (id: string) =>
  data(await apiClient.post<ApiResponse<Campaign>>(`/admin/campaigns/${id}/cancel`));

export interface NoticeTemplate {
  kind: string;
  title: string;
  body: string;
  deep_link: string;
  is_active: boolean;
  placeholders: string[];
  updated_at: string;
}

export const fetchTemplates = async () =>
  data(await apiClient.get<ApiResponse<NoticeTemplate[]>>('/admin/notification-templates'));

export const updateTemplate = async (
  kind: string,
  input: { title?: string; body?: string; deep_link?: string; is_active?: boolean },
) =>
  data(
    await apiClient.patch<ApiResponse<NoticeTemplate>>(`/admin/notification-templates/${kind}`, input),
  );
