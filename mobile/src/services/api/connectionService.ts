import { apiClient } from './client';
import {
  BlockedMember,
  ConnectionItem,
  Contact,
  Interest,
  InterestAction,
  InterestDirection,
  InterestItem,
  InterestStatus,
  ListPage,
  Relationship,
  ReportCategory,
  ReportKind,
  ReportReason,
  ShortlistItem,
} from './connectionTypes';
import { RESULTS_PER_PAGE } from './discoveryService';
import { ApiResponse } from './types';

function unwrap<T>(response: { data: ApiResponse<T> }): T {
  return response.data.data as T;
}

function toPage<T>(response: { data: ApiResponse<T[]> }): ListPage<T> {
  const items = response.data.data ?? [];
  const meta = response.data.meta ?? {};
  const page = Number(meta.page ?? 1);
  const pageSize = Number(meta.page_size ?? RESULTS_PER_PAGE);
  const total = Number(meta.total ?? items.length);
  return { items, page, total, hasMore: page * pageSize < total };
}

const paging = (page: number) => ({ page, page_size: RESULTS_PER_PAGE });

export const connectionService = {
  sendInterest: async (profileId: string) =>
    unwrap(
      await apiClient.post<ApiResponse<Interest>>('/interests', {
        profile_id: profileId,
      }),
    ),

  /** Accept or reject (received), or withdraw (sent). */
  answerInterest: async (interestId: string, action: InterestAction) =>
    unwrap(
      await apiClient.patch<ApiResponse<Interest>>(`/interests/${interestId}`, {
        action,
      }),
    ),

  interests: async (
    direction: InterestDirection,
    status: InterestStatus,
    page: number,
  ) =>
    toPage(
      await apiClient.get<ApiResponse<InterestItem[]>>(
        `/interests/${direction}`,
        { params: { ...paging(page), status } },
      ),
    ),

  connections: async (page: number) =>
    toPage(
      await apiClient.get<ApiResponse<ConnectionItem[]>>('/connections', {
        params: paging(page),
      }),
    ),

  shortlist: async (page: number) =>
    toPage(
      await apiClient.get<ApiResponse<ShortlistItem[]>>('/shortlist', {
        params: paging(page),
      }),
    ),

  addToShortlist: async (profileId: string, note?: string) => {
    await apiClient.post('/shortlist', { profile_id: profileId, note });
  },

  removeFromShortlist: async (profileId: string) => {
    await apiClient.delete(`/shortlist/${profileId}`);
  },

  relationship: async (profileId: string) =>
    unwrap(
      await apiClient.get<ApiResponse<Relationship>>(
        `/profiles/${profileId}/relationship`,
      ),
    ),

  contact: async (profileId: string) =>
    unwrap(
      await apiClient.get<ApiResponse<Contact>>(
        `/profiles/${profileId}/contact`,
      ),
    ),

  blocked: async () =>
    unwrap(await apiClient.get<ApiResponse<BlockedMember[]>>('/blocks')) ?? [],

  block: async (profileId: string) => {
    await apiClient.post(`/blocks/${profileId}`);
  },

  unblock: async (profileId: string) => {
    await apiClient.delete(`/blocks/${profileId}`);
  },

  reportCategories: async (kind: ReportKind) =>
    unwrap(
      await apiClient.get<ApiResponse<ReportCategory[]>>(
        '/reports/categories',
        {
          params: { kind },
        },
      ),
    ),

  report: async (
    profileId: string,
    reason: ReportReason,
    details: string,
    alsoBlock: boolean,
  ) => {
    await apiClient.post('/reports', {
      profile_id: profileId,
      reason,
      details: details.trim() || null,
      block: alsoBlock,
    });
  },
};
