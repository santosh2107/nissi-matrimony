import { ChatMessage, Presence } from '../../services/api';

const pad = (value: number) => String(value).padStart(2, '0');

export function clockTime(iso: string): string {
  const date = new Date(iso);
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** Time today, otherwise the date. */
export function shortWhen(iso: string, now: Date = new Date()): string {
  const date = new Date(iso);
  if (date.toDateString() === now.toDateString()) {
    return clockTime(iso);
  }
  return `${pad(date.getDate())}/${pad(
    date.getMonth() + 1,
  )}/${date.getFullYear()}`;
}

export function presenceText(presence: Presence): string | null {
  if (presence.online) {
    return 'Online';
  }
  if (presence.last_seen_at) {
    return `Last seen ${shortWhen(presence.last_seen_at)}`;
  }
  return null;
}

export function messagePreview(message: ChatMessage): string {
  if (message.kind === 'image') {
    return message.body ? `Photo · ${message.body}` : 'Photo';
  }
  if (message.kind === 'document') {
    return message.attachment?.file_name ?? 'Document';
  }
  return message.body ?? '';
}
