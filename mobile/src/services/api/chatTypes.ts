import { ReportReason } from './connectionTypes';
import { ProfileCard } from './discoveryTypes';

export type MessageKind = 'text' | 'image' | 'document';
/** How far the member's own message got. Null on messages from the other member. */
export type MessageStatus = 'sent' | 'delivered' | 'read';

export interface ChatAttachment {
  id: string;
  kind: 'image' | 'document';
  file_name: string;
  content_type: string;
  size_bytes: number;
  width: number | null;
  height: number | null;
  /** Short-lived signed links, relative to API_BASE_URL. */
  url: string;
  thumbnail_url: string | null;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  sender_id: string;
  client_message_id: string;
  seq: number;
  kind: MessageKind;
  body: string | null;
  attachment: ChatAttachment | null;
  status: MessageStatus | null;
  created_at: string;
}

/** Null values mean the member hides their online status. */
export interface Presence {
  online: boolean | null;
  last_seen_at: string | null;
}

export interface Conversation {
  id: string;
  other_user_id: string;
  profile: ProfileCard | null;
  last_message: ChatMessage | null;
  unread_count: number;
  presence: Presence;
  /** The latest of the member's messages the other member has read. */
  read_up_to_seq: number;
}

export interface ConversationList {
  items: Conversation[];
  unreadTotal: number;
}

export interface PickedFile {
  uri: string;
  type: string;
  name: string;
}

export interface ChatReport {
  reason: ReportReason;
  details: string;
  block: boolean;
}

/** Frames the chat socket sends. */
export type ChatEvent =
  | { type: 'ready'; user_id: string }
  | { type: 'message'; message: ChatMessage }
  | { type: 'ack'; client_message_id: string; message: ChatMessage }
  | {
      type: 'receipt';
      conversation_id: string;
      user_id: string;
      status: 'delivered' | 'read';
      up_to_seq: number;
    }
  | { type: 'typing'; conversation_id: string; user_id: string }
  | {
      type: 'error';
      code: string;
      message: string;
      client_message_id?: string | null;
    }
  | { type: 'pong' };

/** Frames the app sends on the chat socket. */
export type ChatCommand =
  | {
      type: 'send';
      conversation_id: string;
      client_message_id: string;
      body: string | null;
      attachment_id: string | null;
    }
  | { type: 'typing'; conversation_id: string }
  | { type: 'read'; conversation_id: string; seq: number }
  | { type: 'ping' };

export type SocketStatus = 'offline' | 'connecting' | 'online';
