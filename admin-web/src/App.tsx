import { Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './auth/ProtectedRoute';
import { RequireRole } from './auth/RequireRole';
import {
  AUDITOR_ROLES,
  CONTENT_ROLES,
  EXPORT_ROLES,
  FINANCE_ROLES,
  MODERATOR_ROLES,
  REVIEWER_ROLES,
  SUPER_ADMIN_ROLES,
  USERS_ROLES,
} from './auth/roles';
import { StaffAuthProvider } from './auth/StaffAuthProvider';
import { DashboardLayout } from './layouts/DashboardLayout';
import { AuditLog } from './pages/audit/AuditLog';
import { Coupons } from './pages/billing/Coupons';
import { Payments } from './pages/billing/Payments';
import { Plans } from './pages/billing/Plans';
import { Campaigns } from './pages/campaigns/Campaigns';
import { Templates } from './pages/campaigns/Templates';
import { Banners } from './pages/content/Banners';
import { ContentPages } from './pages/content/ContentPages';
import { MasterData } from './pages/content/MasterData';
import { Dashboard } from './pages/Dashboard';
import { Exports } from './pages/exports/Exports';
import { Login } from './pages/Login';
import { MemberDetail } from './pages/members/MemberDetail';
import { Members } from './pages/members/Members';
import { ProfileQueue } from './pages/profiles/ProfileQueue';
import { ProfileReview } from './pages/profiles/ProfileReview';
import { ReportQueue } from './pages/reports/ReportQueue';
import { ReportReview } from './pages/reports/ReportReview';
import { Settings } from './pages/settings/Settings';
import { Staff } from './pages/staff/Staff';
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
            <Route element={<RequireRole roles={USERS_ROLES} />}>
              <Route path="members" element={<Members />} />
              <Route path="members/:id" element={<MemberDetail />} />
            </Route>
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
            <Route element={<RequireRole roles={CONTENT_ROLES} />}>
              <Route path="banners" element={<Banners />} />
              <Route path="pages" element={<ContentPages />} />
              <Route path="campaigns" element={<Campaigns />} />
              <Route path="notice-wording" element={<Templates />} />
            </Route>
            <Route element={<RequireRole roles={EXPORT_ROLES} />}>
              <Route path="exports" element={<Exports />} />
            </Route>
            <Route element={<RequireRole roles={SUPER_ADMIN_ROLES} />}>
              <Route path="master-data" element={<MasterData />} />
              <Route path="staff" element={<Staff />} />
              <Route path="settings" element={<Settings />} />
            </Route>
          </Route>
        </Route>
      </Routes>
    </StaffAuthProvider>
  );
}

export default App;
