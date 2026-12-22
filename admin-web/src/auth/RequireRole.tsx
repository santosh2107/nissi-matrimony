import { Outlet } from 'react-router-dom';
import { hasAnyRole, type StaffRole } from './roles';
import { useStaffAuth } from './useStaffAuth';

/** Layout route for pages only some roles use. Only UX: the API checks again. */
export function RequireRole({ roles }: { roles: StaffRole[] }) {
  const { state } = useStaffAuth();
  const userRoles = state.status === 'signedIn' ? state.user.roles : [];
  if (!hasAnyRole(userRoles, roles)) {
    return (
      <div role="alert">
        <h1>No access</h1>
        <p>Your role does not include this page.</p>
      </div>
    );
  }
  return <Outlet />;
}
