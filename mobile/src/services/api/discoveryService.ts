import { apiClient } from './client';
import {
  ProfileCard,
  PublicProfile,
  RecentSearch,
  ResultPage,
  SavedSearch,
  SearchFilters,
  SortOrder,
} from './discoveryTypes';
import { ApiResponse } from './types';

/** How many results each request asks for; the server may send fewer. */
export const RESULTS_PER_PAGE = 20;

function unwrap<T>(response: { data: ApiResponse<T> }): T {
  return response.data.data as T;
}

function toPage(response: { data: ApiResponse<ProfileCard[]> }): ResultPage {
  const items = response.data.data ?? [];
  const meta = response.data.meta ?? {};
  const page = Number(meta.page ?? 1);
  const pageSize = Number(meta.page_size ?? RESULTS_PER_PAGE);
  const total = Number(meta.total ?? items.length);
  return {
    items,
    page,
    total,
    hasMore: page * pageSize < total,
    near: meta.near as ResultPage['near'],
  };
}

/** Drops filters that mean "any", so the request carries only real filters. */
export function activeFilters(filters: SearchFilters): SearchFilters {
  return Object.fromEntries(
    Object.entries(filters).filter(
      ([, value]) =>
        value !== null &&
        value !== undefined &&
        value !== '' &&
        value !== false &&
        !(Array.isArray(value) && value.length === 0),
    ),
  ) as SearchFilters;
}

// Lists go as repeated keys (religions=a&religions=b), as the API expects.
const repeatLists = { indexes: null };

export const discoveryService = {
  search: async (filters: SearchFilters, sort: SortOrder, page: number) =>
    toPage(
      await apiClient.get<ApiResponse<ProfileCard[]>>('/discovery/profiles', {
        params: {
          ...activeFilters(filters),
          sort,
          page,
          page_size: RESULTS_PER_PAGE,
        },
        paramsSerializer: repeatLists,
      }),
    ),

  newProfiles: async (page: number) =>
    toPage(
      await apiClient.get<ApiResponse<ProfileCard[]>>('/discovery/new', {
        params: { page, page_size: RESULTS_PER_PAGE },
      }),
    ),

  nearby: async (page: number) =>
    toPage(
      await apiClient.get<ApiResponse<ProfileCard[]>>('/discovery/nearby', {
        params: { page, page_size: RESULTS_PER_PAGE },
      }),
    ),

  getProfile: async (id: string) =>
    unwrap(await apiClient.get<ApiResponse<PublicProfile>>(`/profiles/${id}`)),

  recordView: async (id: string) => {
    await apiClient.post(`/profiles/${id}/view`);
  },

  savedSearches: async () =>
    unwrap(await apiClient.get<ApiResponse<SavedSearch[]>>('/saved-searches')),

  saveSearch: async (name: string, filters: SearchFilters) =>
    unwrap(
      await apiClient.post<ApiResponse<SavedSearch>>('/saved-searches', {
        name,
        filters: activeFilters(filters),
      }),
    ),

  deleteSavedSearch: async (id: string) => {
    await apiClient.delete(`/saved-searches/${id}`);
  },

  recentSearches: async () =>
    unwrap(
      await apiClient.get<ApiResponse<RecentSearch[]>>('/discovery/history'),
    ),

  clearRecentSearches: async () => {
    await apiClient.delete('/discovery/history');
  },
};
