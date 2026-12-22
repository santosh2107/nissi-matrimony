/**
 * Which staff roles see which part of the portal. These mirror the API's checks
 * (backend/app/modules/admin/permissions.py, and the role sets in profiles, moderation and
 * billing) and only decide what is shown: the API refuses anything a role may not do.
 */
export type StaffRole =
  | 'super_admin'
  | 'verification_staff'
  | 'support_staff'
  | 'finance_staff';

export const ALL_STAFF_ROLES: StaffRole[] = [
  'super_admin',
  'verification_staff',
  'support_staff',
  'finance_staff',
];

export const REVIEWER_ROLES: StaffRole[] = ['super_admin', 'verification_staff'];
export const MODERATOR_ROLES: StaffRole[] = ['super_admin', 'support_staff'];
export const AUDITOR_ROLES: StaffRole[] = ['super_admin'];
export const FINANCE_ROLES: StaffRole[] = ['super_admin', 'finance_staff'];
/** users.read: every staff role may look members up. */
export const USERS_ROLES: StaffRole[] = ALL_STAFF_ROLES;
/** content.manage and campaigns.manage. */
export const CONTENT_ROLES: StaffRole[] = ['super_admin', 'support_staff'];
/** master_data.manage, settings.manage and staff.manage. */
export const SUPER_ADMIN_ROLES: StaffRole[] = ['super_admin'];
/** Any export.* permission; each kind is checked again by the API. */
export const EXPORT_ROLES: StaffRole[] = ['super_admin', 'support_staff', 'finance_staff'];

export const EXPORTS_BY_ROLE: Record<StaffRole, string[]> = {
  super_admin: ['members', 'payments', 'reports', 'audit'],
  support_staff: ['members', 'reports'],
  finance_staff: ['payments'],
  verification_staff: [],
};

export const ROLE_LABELS: Record<StaffRole, string> = {
  super_admin: 'Super admin',
  verification_staff: 'Verification',
  support_staff: 'Support',
  finance_staff: 'Finance',
};

export function hasAnyRole(
  roles: readonly string[],
  allowed: readonly StaffRole[] | undefined,
): boolean {
  return !allowed || allowed.some(role => roles.includes(role));
}
