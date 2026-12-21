import { Route, Routes } from 'react-router-dom';
import { DashboardLayout } from './layouts/DashboardLayout';
import { Dashboard } from './pages/Dashboard';
import { ComingSoon } from './pages/ComingSoon';

function App() {
  return (
    <Routes>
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
    </Routes>
  );
}

export default App;
