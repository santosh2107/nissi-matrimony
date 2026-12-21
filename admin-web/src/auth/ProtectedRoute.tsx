import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { hasStaffSession } from './session';

/** Layout route: renders its children only for signed-in staff. */
export function ProtectedRoute() {
  const location = useLocation();

  if (!hasStaffSession()) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}
