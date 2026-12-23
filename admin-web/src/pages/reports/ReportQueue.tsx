import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  fetchReportQueue,
  normalizeApiError,
  type Page,
  type ReportKind,
  type ReportQueueItem,
  type ReportStatus,
} from '../../services/api';
import { formatDate } from '../profiles/labels';
import { LoadError, Pagination } from '../shared/Pagination';
import { KIND_LABELS, REPORT_STATUS_LABELS } from './labels';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: Page<ReportQueueItem> };

const KINDS: ReportKind[] = ['profile', 'conversation'];
const STATUSES: ReportStatus[] = ['open', 'resolved', 'dismissed'];

export function ReportQueue() {
  const [kind, setKind] = useState<ReportKind>('profile');
  const [status, setStatus] = useState<ReportStatus>('open');
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  useEffect(() => {
    let isCurrent = true;
    fetchReportQueue(kind, status, page)
      .then(result => isCurrent && setState({ status: 'ready', page: result }))
      .catch(
        error =>
          isCurrent &&
          setState({ status: 'error', message: normalizeApiError(error).message }),
      );
    return () => {
      isCurrent = false;
    };
  }, [kind, status, page, attempt]);

  const show = (next: () => void) => {
    setState({ status: 'loading' });
    next();
  };

  return (
    <div className="profiles">
      <h1>Reports</h1>
      <div className="profiles__toolbar">
      <div className="profiles__filters" role="tablist" aria-label="Kind">
        {KINDS.map(option => (
          <button
            key={option}
            role="tab"
            aria-selected={kind === option}
            className={`profiles__filter ${kind === option ? 'profiles__filter--active' : ''}`}
            onClick={() =>
              kind !== option &&
              show(() => {
                setKind(option);
                setPage(1);
              })
            }>
            {KIND_LABELS[option]}
          </button>
        ))}
      </div>
      <div className="profiles__filters" role="tablist" aria-label="Status">
        {STATUSES.map(option => (
          <button
            key={option}
            role="tab"
            aria-selected={status === option}
            className={`profiles__filter ${status === option ? 'profiles__filter--active' : ''}`}
            onClick={() =>
              status !== option &&
              show(() => {
                setStatus(option);
                setPage(1);
              })
            }>
            {REPORT_STATUS_LABELS[option]}
          </button>
        ))}
      </div>
      </div>

      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && (
        <LoadError message={state.message} onRetry={() => show(() => setAttempt(a => a + 1))} />
      )}
      {state.status === 'ready' && state.page.items.length === 0 && (
        <p className="profiles__muted">No reports here.</p>
      )}
      {state.status === 'ready' && state.page.items.length > 0 && (
        <>
          <table className="profiles__table">
            <thead>
              <tr>
                <th>Reported member</th>
                <th>Reason</th>
                <th>Reported by</th>
                <th>Filed</th>
                <th>Reporters</th>
                <th>Assigned</th>
              </tr>
            </thead>
            <tbody>
              {state.page.items.map(item => (
                <tr key={item.id}>
                  <td>
                    <Link to={`/reports/${item.kind}/${item.id}`}>
                      {item.reported.full_name ?? item.reported.profile_id ?? 'Member'}
                    </Link>
                    {item.flagged && (
                      <strong className="profiles__error"> · Flagged</strong>
                    )}
                  </td>
                  <td>{item.category.label}</td>
                  <td>{item.reporter.full_name ?? item.reporter.profile_id ?? '—'}</td>
                  <td>{formatDate(item.created_at)}</td>
                  <td>{item.open_reporters}</td>
                  <td>{item.assigned_to_me ? 'You' : item.assigned ? 'Someone else' : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination
            page={state.page.page}
            pageSize={state.page.pageSize}
            total={state.page.total}
            noun="reports"
            onChange={next => show(() => setPage(next))}
          />
        </>
      )}
    </div>
  );
}
