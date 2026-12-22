import { apiClient } from './client';
import { ApiResponse } from './types';
import {
  AppConfig,
  Banner,
  InfoPage,
  MasterCategory,
  MasterItem,
  PageSlug,
} from './contentTypes';

function unwrap<T>(response: { data: ApiResponse<T> }): T {
  return response.data.data as T;
}

export const contentService = {
  /** Banners live now for this member; empty when staff switch banners off. */
  banners: async () =>
    unwrap(await apiClient.get<ApiResponse<Banner[]>>('/banners')) ?? [],

  /** A published page; a page not written yet answers 404. */
  page: async (slug: PageSlug) =>
    unwrap(await apiClient.get<ApiResponse<InfoPage>>(`/pages/${slug}`)),

  appConfig: async () =>
    unwrap(await apiClient.get<ApiResponse<AppConfig>>('/app-config')),

  masterData: async (category: MasterCategory, parentId?: string) =>
    unwrap(
      await apiClient.get<ApiResponse<MasterItem[]>>('/master-data', {
        params: { category, ...(parentId ? { parent_id: parentId } : {}) },
      }),
    ) ?? [],
};
