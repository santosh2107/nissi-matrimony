import { apiClient } from './client';
import {
  ChatAttachment,
  ChatMessage,
  ChatReport,
  Conversation,
  ConversationList,
  PickedFile,
} from './chatTypes';
import { ApiResponse } from './types';

function unwrap<T>(response: { data: ApiResponse<T> }): T {
  return response.data.data as T;
}

export const MESSAGES_PER_PAGE = 30;

/** A unique id for a new message, so a resend after a lost reply is not a duplicate. */
export function newClientMessageId(): string {
  const random = Math.random().toString(36).slice(2, 10).padEnd(8, '0');
  return `m-${Date.now().toString(36)}-${random}`;
}

export const chatService = {
  conversations: async (): Promise<ConversationList> => {
    const response = await apiClient.get<ApiResponse<Conversation[]>>(
      '/conversations',
    );
    return {
      items: response.data.data ?? [],
      unreadTotal: Number(response.data.meta?.unread_total ?? 0),
    };
  },

  /** Opens the conversation with a connected member, creating it the first time. */
  start: async (profileId: string) =>
    unwrap(
      await apiClient.post<ApiResponse<Conversation>>('/conversations', {
        profile_id: profileId,
      }),
    ),

  conversation: async (conversationId: string) =>
    unwrap(
      await apiClient.get<ApiResponse<Conversation>>(
        `/conversations/${conversationId}`,
      ),
    ),

  /** Oldest first. `before_seq` pages back; `after_seq` catches up after a reconnect. */
  messages: async (
    conversationId: string,
    query: { before_seq?: number; after_seq?: number; limit?: number } = {},
  ) =>
    unwrap(
      await apiClient.get<ApiResponse<ChatMessage[]>>(
        `/conversations/${conversationId}/messages`,
        { params: { limit: MESSAGES_PER_PAGE, ...query } },
      ),
    ) ?? [],

  /** Sends without the socket. Sending the same client id again is harmless. */
  send: async (
    conversationId: string,
    clientMessageId: string,
    body: string | null,
    attachmentId: string | null,
  ) =>
    unwrap(
      await apiClient.post<ApiResponse<ChatMessage>>(
        `/conversations/${conversationId}/messages`,
        {
          client_message_id: clientMessageId,
          body,
          attachment_id: attachmentId,
        },
      ),
    ),

  uploadAttachment: async (conversationId: string, file: PickedFile) => {
    const form = new FormData();
    form.append('conversation_id', conversationId);
    // React Native's FormData sends a file given its uri, type and name.
    form.append('file', file as unknown as Blob);
    return unwrap(
      await apiClient.post<ApiResponse<ChatAttachment>>('/attachments', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
      }),
    );
  },

  /** Marks this message and every earlier one read. */
  markRead: async (messageId: string) => {
    await apiClient.patch(`/messages/${messageId}/read`);
  },

  deleteForMe: async (messageId: string) => {
    await apiClient.delete(`/messages/${messageId}`);
  },

  report: async (conversationId: string, report: ChatReport) => {
    await apiClient.post(`/conversations/${conversationId}/report`, {
      reason: report.reason,
      details: report.details.trim() || null,
      block: report.block,
    });
  },
};
