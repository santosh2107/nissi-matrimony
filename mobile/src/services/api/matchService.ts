import { apiClient } from './client';
import { RESULTS_PER_PAGE } from './discoveryService';
import {
  MatchCard,
  MatchFeedback,
  MatchPage,
  MatchScore,
  MustHave,
} from './matchTypes';
import { ApiResponse } from './types';

function unwrap<T>(response: { data: ApiResponse<T> }): T {
  return response.data.data as T;
}

function toPage(response: { data: ApiResponse<MatchCard[]> }): MatchPage {
  const items = response.data.data ?? [];
  const meta = response.data.meta ?? {};
  const page = Number(meta.page ?? 1);
  const pageSize = Number(meta.page_size ?? items.length);
  const total = Number(meta.total ?? items.length);
  return { items, page, total, hasMore: page * pageSize < total };
}

export const matchService = {
  recommended: async (page: number, onlyNew = false) =>
    toPage(
      await apiClient.get<ApiResponse<MatchCard[]>>('/matches/recommended', {
        params: {
          page,
          page_size: RESULTS_PER_PAGE,
          ...(onlyNew ? { only_new: true } : {}),
        },
      }),
    ),

  /** Today's matches; one page, chosen once a day. */
  daily: async () =>
    toPage(await apiClient.get<ApiResponse<MatchCard[]>>('/matches/daily')),

  score: async (profileId: string) =>
    unwrap(
      await apiClient.get<ApiResponse<MatchScore>>(
        `/matches/${profileId}/score`,
      ),
    ),

  /** Pass null to take back earlier feedback. */
  giveFeedback: async (profileId: string, action: MatchFeedback | null) => {
    await apiClient.post('/matches/feedback', {
      profile_id: profileId,
      action: action ?? 'clear',
    });
  },

  mustHaves: async () =>
    unwrap(
      await apiClient.get<ApiResponse<{ must_have: MustHave[] }>>(
        '/matches/preferences',
      ),
    ).must_have,

  setMustHaves: async (mustHave: MustHave[]) =>
    unwrap(
      await apiClient.patch<ApiResponse<{ must_have: MustHave[] }>>(
        '/matches/preferences',
        { must_have: mustHave },
      ),
    ).must_have,
};
