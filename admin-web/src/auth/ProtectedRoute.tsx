import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useStaffAuth } from './useStaffAuth';

/**
 * Layout route: renders its children only for signed-in staff.
 *
 * This only decides what the browser shows. The API authorizes every request.
 */
export function ProtectedRoute() {
  const { state } = useStaffAuth();
  const location = useLocation();

  if (state.status === 'restoring') {
    return <p role="status">Loading…</p>;
  }
  if (state.status === 'signedOut') {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}
