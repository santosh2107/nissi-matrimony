import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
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

/** Whole-number share of a total, or null when there is nothing to divide. */
function share(part: number, total: number): number | null {
  return total > 0 ? Math.round((part / total) * 100) : null;
}

function Figure({
  label,
  value,
  hint,
  percent,
  percentOf = 'of members',
}: {
  label: string;
  value: string | number;
  hint?: string;
  /** Draws a thin bar showing this share of all members. */
  percent?: number | null;
  /** What the bar measures, read after the percentage. */
  percentOf?: string;
}) {
  return (
    <div className="dashboard__figure">
      <span className="dashboard__label">{label}</span>
      <strong className="dashboard__value">{value}</strong>
      {percent != null && (
        <div
          className="dashboard__meter"
          role="meter"
          aria-label={`${label}: ${percent}% ${percentOf}`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={percent}>
          <span style={{ width: `${percent}%` }} />
        </div>
      )}
      {(hint || percent != null) && (
        <span className="dashboard__hint">
          {[percent != null ? `${percent}% ${percentOf}` : null, hint].filter(Boolean).join(' · ')}
        </span>
      )}
    </div>
  );
}

/** A queue that needs staff: its count and a link to work through it. */
function Task({ label, count, to }: { label: string; count: number; to: string }) {
  const waiting = count > 0;
  return (
    <Link to={to} className={`dashboard__task ${waiting ? 'dashboard__task--waiting' : ''}`}>
      <span className="dashboard__label">{label}</span>
      <strong className="dashboard__value">{count}</strong>
      <span className="dashboard__action">{waiting ? 'Review now →' : 'All clear'}</span>
    </Link>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="dashboard__section">
      <h2 className="dashboard__heading">{title}</h2>
      <div className="dashboard__grid">{children}</div>
    </section>
  );
}

function HealthBadge({ name, state }: { name: string; state: string }) {
  const ok = state === 'up';
  return (
    <span className={`dashboard__badge ${ok ? 'dashboard__badge--ok' : 'dashboard__badge--error'}`}>
      <span className="dashboard__dot" aria-hidden="true" />
      {name}: {state}
    </span>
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
    <div className="dashboard">
      <header className="dashboard__header">
        <div>
          <h1>Dashboard</h1>
          {figures.status === 'success' && (
            <p className="dashboard__subtitle">
              Live figures; “active” and “new” cover the last {figures.value.window_days} days.
            </p>
          )}
        </div>
        <div className="dashboard__health" aria-label="Backend connectivity">
          {health.status === 'loading' && <span className="dashboard__hint">Checking backend health…</span>}
          {health.status === 'success' && (
            <>
              <HealthBadge name="Database" state={health.value.database} />
              <HealthBadge name="Cache" state={health.value.cache} />
            </>
          )}
          {health.status === 'error' && (
            <span className="dashboard__badge dashboard__badge--error">
              <span className="dashboard__dot" aria-hidden="true" />
              Unable to reach backend: {health.message}
            </span>
          )}
        </div>
      </header>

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
    </div>
  );
}

function Figures({ data }: { data: AdminDashboard }) {
  const days = `last ${data.window_days} days`;
  const total = data.members.total;
  const money = (paise: number) => formatMoney(paise, data.revenue?.currency ?? 'INR');
  return (
    <>
      <Section title="Needs attention">
        <Task label="Profiles waiting" count={data.profiles.pending} to="/profiles" />
        {data.pending_verifications !== null && (
          <Task label="ID checks waiting" count={data.pending_verifications} to="/verification" />
        )}
        {data.open_reports !== null && <Task label="Open reports" count={data.open_reports} to="/reports" />}
      </Section>

      <Section title="Members">
        <Figure
          label="Members"
          value={total}
          percent={share(data.profiles.approved, total)}
          percentOf={`approved (${data.profiles.approved} profiles)`}
        />
        <Figure label="Active" value={data.members.active} percent={share(data.members.active, total)} hint={days} />
        <Figure label="New" value={data.members.new} hint={days} />
        <Figure
          label="Premium"
          value={data.members.premium}
          percent={share(data.members.premium, total)}
          hint="membership running now"
        />
      </Section>

      {data.revenue && (
        <Section title="Revenue">
          <Figure label="Collected" value={money(data.revenue.recent_paise)} hint={days} />
          <Figure label="Collected" value={money(data.revenue.total_paise)} hint="all time" />
          <Figure label="Refunded" value={money(data.revenue.refunded_paise)} hint="all time" />
        </Section>
      )}
    </>
  );
}
