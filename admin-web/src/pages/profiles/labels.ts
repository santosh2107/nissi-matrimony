import type { ProfileStatus } from '../../services/api';

export const STATUS_LABELS: Record<ProfileStatus, string> = {
  draft: 'Draft',
  pending_approval: 'Waiting for approval',
  approved: 'Approved',
  rejected: 'Rejected',
};

/** Turns an API value such as `never_married` into "Never married". */
export function humanize(value: string | number | string[] | null): string {
  if (value === null || value === '') {
    return '—';
  }
  if (Array.isArray(value)) {
    return value.length ? value.join(', ') : '—';
  }
  const text = String(value).replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleString() : '—';
}
