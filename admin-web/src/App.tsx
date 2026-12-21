import { Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './auth/ProtectedRoute';
import { StaffAuthProvider } from './auth/StaffAuthProvider';
import { DashboardLayout } from './layouts/DashboardLayout';
import { Dashboard } from './pages/Dashboard';
import { ComingSoon } from './pages/ComingSoon';
import { Login } from './pages/Login';

function App() {
  return (
    <StaffAuthProvider>
      <Routes>
        <Route path="login" element={<Login />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<DashboardLayout />}>
            <Route index element={<Dashboard />} />
            <Route
              path="profiles"
              element={<ComingSoon title="Profiles" />}
            />
            <Route
              path="verification"
              element={<ComingSoon title="Verification" />}
            />
            <Route
              path="subscriptions"
              element={<ComingSoon title="Subscriptions" />}
            />
            <Route path="settings" element={<ComingSoon title="Settings" />} />
          </Route>
        </Route>
      </Routes>
    </StaffAuthProvider>
  );
}

export default App;
