import { Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './auth/ProtectedRoute';
import { RequireRole } from './auth/RequireRole';
import { AUDITOR_ROLES, FINANCE_ROLES, MODERATOR_ROLES, REVIEWER_ROLES } from './auth/roles';
import { StaffAuthProvider } from './auth/StaffAuthProvider';
import { DashboardLayout } from './layouts/DashboardLayout';
import { AuditLog } from './pages/audit/AuditLog';
import { Coupons } from './pages/billing/Coupons';
import { Payments } from './pages/billing/Payments';
import { Plans } from './pages/billing/Plans';
import { Dashboard } from './pages/Dashboard';
import { ComingSoon } from './pages/ComingSoon';
import { Login } from './pages/Login';
import { ProfileQueue } from './pages/profiles/ProfileQueue';
import { ProfileReview } from './pages/profiles/ProfileReview';
import { ReportQueue } from './pages/reports/ReportQueue';
import { ReportReview } from './pages/reports/ReportReview';
import { VerificationQueue } from './pages/verification/VerificationQueue';
import { VerificationReview } from './pages/verification/VerificationReview';

function App() {
  return (
    <StaffAuthProvider>
      <Routes>
        <Route path="login" element={<Login />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<DashboardLayout />}>
            <Route index element={<Dashboard />} />
            <Route element={<RequireRole roles={REVIEWER_ROLES} />}>
              <Route path="profiles" element={<ProfileQueue />} />
              <Route path="profiles/:id" element={<ProfileReview />} />
              <Route path="verification" element={<VerificationQueue />} />
              <Route path="verification/:id" element={<VerificationReview />} />
            </Route>
            <Route element={<RequireRole roles={MODERATOR_ROLES} />}>
              <Route path="reports" element={<ReportQueue />} />
              <Route path="reports/:kind/:id" element={<ReportReview />} />
            </Route>
            <Route element={<RequireRole roles={AUDITOR_ROLES} />}>
              <Route path="audit-log" element={<AuditLog />} />
            </Route>
            <Route element={<RequireRole roles={FINANCE_ROLES} />}>
              <Route path="plans" element={<Plans />} />
              <Route path="payments" element={<Payments />} />
              <Route path="coupons" element={<Coupons />} />
            </Route>
            <Route path="settings" element={<ComingSoon title="Settings" />} />
          </Route>
        </Route>
      </Routes>
    </StaffAuthProvider>
  );
}

export default App;
