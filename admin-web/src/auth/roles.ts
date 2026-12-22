/**
 * Which staff roles see which part of the portal. These mirror the API's checks
 * (profiles/visibility.py REVIEWER_ROLES, moderation/router.py, billing/router.py) and only decide
 * what is shown: the API refuses anything a role may not do.
 */
export type StaffRole =
  | 'super_admin'
  | 'verification_staff'
  | 'support_staff'
  | 'finance_staff';

export const REVIEWER_ROLES: StaffRole[] = ['super_admin', 'verification_staff'];
export const MODERATOR_ROLES: StaffRole[] = ['super_admin', 'support_staff'];
export const AUDITOR_ROLES: StaffRole[] = ['super_admin'];
export const FINANCE_ROLES: StaffRole[] = ['super_admin', 'finance_staff'];

export function hasAnyRole(
  roles: readonly string[],
  allowed: readonly StaffRole[] | undefined,
): boolean {
  return !allowed || allowed.some(role => roles.includes(role));
}
