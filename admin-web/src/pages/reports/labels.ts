import type { ReportKind, ReportResolution, ReportStatus } from '../../services/api';

export const KIND_LABELS: Record<ReportKind, string> = {
  profile: 'Profile reports',
  conversation: 'Conversation reports',
};

export const REPORT_STATUS_LABELS: Record<ReportStatus, string> = {
  open: 'Open',
  resolved: 'Resolved',
  dismissed: 'Dismissed',
};

export const RESOLUTION_LABELS: Record<ReportResolution, string> = {
  dismiss: 'Dismiss (unfounded)',
  no_action: 'Close without action',
  warn: 'Warn the member',
  suspend: 'Suspend the member',
};
