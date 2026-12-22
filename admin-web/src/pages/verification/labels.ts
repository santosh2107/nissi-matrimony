import type { VerificationStatus } from '../../services/api';

export const VERIFICATION_LABELS: Record<VerificationStatus, string> = {
  pending: 'Waiting for review',
  approved: 'Approved',
  rejected: 'Rejected',
};
