import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  fetchVerificationQueue,
  normalizeApiError,
  type Page,
  type VerificationQueueItem,
  type VerificationStatus,
} from '../../services/api';
import { formatDate, humanize } from '../profiles/labels';
import { LoadError, Pagination } from '../shared/Pagination';
import { VERIFICATION_LABELS } from './labels';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: Page<VerificationQueueItem> };

const FILTERS: VerificationStatus[] = ['pending', 'approved', 'rejected'];

export function VerificationQueue() {
  const [filter, setFilter] = useState<VerificationStatus>('pending');
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  useEffect(() => {
    let isCurrent = true;
    fetchVerificationQueue(filter, page)
      .then(result => isCurrent && setState({ status: 'ready', page: result }))
      .catch(
        error =>
          isCurrent &&
          setState({ status: 'error', message: normalizeApiError(error).message }),
      );
    return () => {
      isCurrent = false;
    };
  }, [filter, page, attempt]);

  const show = (next: () => void) => {
    setState({ status: 'loading' });
    next();
  };

  return (
    <div className="profiles">
      <h1>Identity verification</h1>
      <p className="profiles__muted">
        Optional identity documents sent by members. Documents are deleted
        automatically some days after a decision.
      </p>
      <div className="profiles__filters" role="tablist" aria-label="Status">
        {FILTERS.map(status => (
          <button
            key={status}
            role="tab"
            aria-selected={filter === status}
            className={`profiles__filter ${filter === status ? 'profiles__filter--active' : ''}`}
            onClick={() =>
              filter !== status &&
              show(() => {
                setFilter(status);
                setPage(1);
              })
            }>
            {VERIFICATION_LABELS[status]}
          </button>
        ))}
      </div>

      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && (
        <LoadError message={state.message} onRetry={() => show(() => setAttempt(a => a + 1))} />
      )}
      {state.status === 'ready' && state.page.items.length === 0 && (
        <p className="profiles__muted">No requests here.</p>
      )}
      {state.status === 'ready' && state.page.items.length > 0 && (
        <>
          <table className="profiles__table">
            <thead>
              <tr>
                <th>Member</th>
                <th>Profile ID</th>
                <th>Document</th>
                <th>Submitted</th>
                <th>Assigned</th>
              </tr>
            </thead>
            <tbody>
              {state.page.items.map(item => (
                <tr key={item.id}>
                  <td>
                    <Link to={`/verification/${item.id}`}>
                      {item.member.full_name ?? 'Unnamed member'}
                    </Link>
                  </td>
                  <td>{item.member.profile_id ?? '—'}</td>
                  <td>{humanize(item.document_type)}</td>
                  <td>{formatDate(item.submitted_at)}</td>
                  <td>{item.assigned_to_me ? 'You' : item.assigned ? 'Someone else' : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination
            page={state.page.page}
            pageSize={state.page.pageSize}
            total={state.page.total}
            noun="requests"
            onChange={next => show(() => setPage(next))}
          />
        </>
      )}
    </div>
  );
}
