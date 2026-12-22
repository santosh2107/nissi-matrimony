import { apiClient } from './client';
import { ApiResponse } from './types';
import {
  AppNotification,
  Dashboard,
  NotificationPage,
  NotificationPreference,
  PreferenceChannel,
  NotificationKind,
} from './notificationTypes';

export const NOTIFICATIONS_PER_PAGE = 20;

function unwrap<T>(response: { data: ApiResponse<T> }): T {
  return response.data.data as T;
}

export const notificationService = {
  dashboard: async () =>
    unwrap(await apiClient.get<ApiResponse<Dashboard>>('/dashboard')),

  list: async (page = 1): Promise<NotificationPage> => {
    const response = await apiClient.get<ApiResponse<AppNotification[]>>(
      '/notifications',
      { params: { page, page_size: NOTIFICATIONS_PER_PAGE } },
    );
    const items = response.data.data ?? [];
    const meta = response.data.meta ?? {};
    const total = Number(meta.total ?? items.length);
    return {
      items,
      page,
      total,
      unread: Number(meta.unread ?? 0),
      hasMore: page * NOTIFICATIONS_PER_PAGE < total,
    };
  },

  markRead: async (id: string) =>
    unwrap(
      await apiClient.patch<ApiResponse<AppNotification>>(
        `/notifications/${id}/read`,
      ),
    ),

  markAllRead: async () =>
    unwrap(
      await apiClient.post<ApiResponse<{ marked: number }>>(
        '/notifications/read-all',
      ),
    ),

  preferences: async () =>
    unwrap(
      await apiClient.get<ApiResponse<NotificationPreference[]>>(
        '/notification-preferences',
      ),
    ),

  setPreference: async (
    kind: NotificationKind,
    channel: PreferenceChannel,
    value: boolean,
  ) =>
    unwrap(
      await apiClient.put<ApiResponse<NotificationPreference[]>>(
        '/notification-preferences',
        { preferences: [{ kind, [channel]: value }] },
      ),
    ),

  /**
   * Registers this device for pushes. Needs a Firebase Cloud Messaging token,
   * which the app gets once the client's Firebase project is set up.
   */
  registerDevice: async (token: string, platform: 'android' | 'ios') =>
    unwrap(
      await apiClient.post<ApiResponse<{ id: string }>>('/devices', {
        token,
        platform,
      }),
    ),

  removeDevice: async (id: string) => {
    await apiClient.delete(`/devices/${id}`);
  },
};
