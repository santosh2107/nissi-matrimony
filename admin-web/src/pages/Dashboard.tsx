import { useCallback, useEffect, useState } from 'react';
import {
  fetchAdminDashboard,
  fetchHealth,
  formatMoney,
  normalizeApiError,
  type AdminDashboard,
  type HealthStatus,
} from '../services/api';
import { LoadError } from './shared/Pagination';
import './Dashboard.css';

type LoadState<T> =
  | { status: 'loading' }
  | { status: 'success'; value: T }
  | { status: 'error'; message: string };

function Figure({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="dashboard__figure">
      <span className="dashboard__label">{label}</span>
      <strong className="dashboard__value">{value}</strong>
      {hint && <span className="dashboard__hint">{hint}</span>}
    </div>
  );
}

/** Figures from live data. Sections the role may not see are not sent by the API. */
export function Dashboard() {
  const [figures, setFigures] = useState<LoadState<AdminDashboard>>({ status: 'loading' });
  const [health, setHealth] = useState<LoadState<HealthStatus>>({ status: 'loading' });

  const load = useCallback(() => {
    fetchAdminDashboard()
      .then(value => setFigures({ status: 'success', value }))
      .catch(error => setFigures({ status: 'error', message: normalizeApiError(error).message }));
  }, []);

  useEffect(() => {
    let isMounted = true;
    load();
    fetchHealth()
      .then(response => {
        if (!isMounted) {
          return;
        }
        if (response.success && response.data) {
          setHealth({ status: 'success', value: response.data });
        } else {
          setHealth({ status: 'error', message: response.error?.message ?? 'Unknown error' });
        }
      })
      .catch(error => {
        if (isMounted) {
          setHealth({ status: 'error', message: normalizeApiError(error).message });
        }
      });
    return () => {
      isMounted = false;
    };
  }, [load]);

  return (
    <div>
      <h1>Dashboard</h1>
      {figures.status === 'loading' && <p className="dashboard__subtitle">Loading figures…</p>}
      {figures.status === 'error' && (
        <LoadError
          message={figures.message}
          onRetry={() => {
            setFigures({ status: 'loading' });
            load();
          }}
        />
      )}
      {figures.status === 'success' && <Figures data={figures.value} />}

      <div className="dashboard__card">
        <h2>Backend connectivity</h2>
        {health.status === 'loading' && <p>Checking backend health…</p>}
        {health.status === 'success' && (
          <p className="dashboard__status dashboard__status--ok">
            Database: {health.value.database} · Cache: {health.value.cache}
          </p>
        )}
        {health.status === 'error' && (
          <p className="dashboard__status dashboard__status--error">
            Unable to reach backend: {health.message}
          </p>
        )}
      </div>
    </div>
  );
}

function Figures({ data }: { data: AdminDashboard }) {
  const days = `last ${data.window_days} days`;
  const money = (paise: number) => formatMoney(paise, data.revenue?.currency ?? 'INR');
  return (
    <>
      <p className="dashboard__subtitle">Live figures; “active” and “new” cover the {days}.</p>
      <h2 className="dashboard__heading">Members</h2>
      <div className="dashboard__grid">
        <Figure label="Members" value={data.members.total} />
        <Figure label="Active" value={data.members.active} hint={days} />
        <Figure label="New" value={data.members.new} hint={days} />
        <Figure label="Premium" value={data.members.premium} hint="membership running now" />
        <Figure label="Approved profiles" value={data.profiles.approved} />
        <Figure label="Profiles waiting" value={data.profiles.pending} />
      </div>
      {(data.pending_verifications !== null || data.open_reports !== null) && (
        <>
          <h2 className="dashboard__heading">Queues</h2>
          <div className="dashboard__grid">
            {data.pending_verifications !== null && (
              <Figure label="ID checks waiting" value={data.pending_verifications} />
            )}
            {data.open_reports !== null && <Figure label="Open reports" value={data.open_reports} />}
          </div>
        </>
      )}
      {data.revenue && (
        <>
          <h2 className="dashboard__heading">Revenue</h2>
          <div className="dashboard__grid">
            <Figure label="Collected" value={money(data.revenue.recent_paise)} hint={days} />
            <Figure label="Collected" value={money(data.revenue.total_paise)} hint="all time" />
            <Figure label="Refunded" value={money(data.revenue.refunded_paise)} hint="all time" />
          </div>
        </>
      )}
    </>
  );
}
