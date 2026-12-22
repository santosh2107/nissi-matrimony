import { apiClient } from './client';
import { API_BASE_URL } from './config';
import {
  PartnerPreferences,
  PickedPhoto,
  PrivacySettings,
  Profile,
  ProfileChanges,
} from './profileTypes';
import { ApiResponse } from './types';

function unwrap<T>(response: { data: ApiResponse<T> }): T {
  return response.data.data as T;
}

export const profileService = {
  getMine: async () =>
    unwrap(await apiClient.get<ApiResponse<Profile>>('/profiles/me')),

  update: async (changes: ProfileChanges) =>
    unwrap(
      await apiClient.patch<ApiResponse<Profile>>('/profiles/me', changes),
    ),

  submit: async () =>
    unwrap(await apiClient.post<ApiResponse<Profile>>('/profiles/me/submit')),

  updatePreferences: async (changes: Partial<PartnerPreferences>) =>
    unwrap(
      await apiClient.patch<ApiResponse<PartnerPreferences>>(
        '/profiles/me/preferences',
        changes,
      ),
    ),

  updatePrivacy: async (changes: Partial<PrivacySettings>) =>
    unwrap(
      await apiClient.patch<ApiResponse<PrivacySettings>>(
        '/profiles/me/privacy',
        changes,
      ),
    ),

  uploadPhoto: async (photo: PickedPhoto) => {
    const form = new FormData();
    // React Native's FormData sends a file given its uri, type and name.
    form.append('file', photo as unknown as Blob);
    return unwrap(
      await apiClient.post<ApiResponse<Profile>>('/profiles/me/photos', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
      }),
    );
  },

  deletePhoto: async (photoId: string) =>
    unwrap(
      await apiClient.delete<ApiResponse<Profile>>(
        `/profiles/me/photos/${photoId}`,
      ),
    ),

  setPrimaryPhoto: async (photoId: string) =>
    unwrap(
      await apiClient.post<ApiResponse<Profile>>(
        `/profiles/me/photos/${photoId}/primary`,
      ),
    ),

  reorderPhotos: async (photoIds: string[]) =>
    unwrap(
      await apiClient.put<ApiResponse<Profile>>('/profiles/me/photos/order', {
        photo_ids: photoIds,
      }),
    ),
};

/** Photo links from the API are relative to its base URL. */
export function mediaUrl(path: string): string {
  return `${API_BASE_URL}${path}`;
}
