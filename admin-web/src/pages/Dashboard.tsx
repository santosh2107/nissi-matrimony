import { useEffect, useState } from 'react';
import { fetchHealth, normalizeApiError, type HealthStatus } from '../services/api';
import './Dashboard.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'success'; health: HealthStatus }
  | { status: 'error'; message: string };

export function Dashboard() {
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  useEffect(() => {
    let isMounted = true;

    fetchHealth()
      .then(response => {
        if (!isMounted) {
          return;
        }
        if (response.success && response.data) {
          setState({ status: 'success', health: response.data });
        } else {
          setState({
            status: 'error',
            message: response.error?.message ?? 'Unknown error',
          });
        }
      })
      .catch(error => {
        if (isMounted) {
          setState({ status: 'error', message: normalizeApiError(error).message });
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  return (
    <div>
      <h1>Dashboard</h1>
      <p className="dashboard__subtitle">
        Foundation placeholder — profile, verification and subscription
        management land in a future sprint.
      </p>

      <div className="dashboard__card">
        <h2>Backend connectivity</h2>
        {state.status === 'loading' && <p>Checking backend health…</p>}
        {state.status === 'success' && (
          <p className="dashboard__status dashboard__status--ok">
            Database: {state.health.database} · Cache: {state.health.cache}
          </p>
        )}
        {state.status === 'error' && (
          <p className="dashboard__status dashboard__status--error">
            Unable to reach backend: {state.message}
          </p>
        )}
      </div>
    </div>
  );
}
