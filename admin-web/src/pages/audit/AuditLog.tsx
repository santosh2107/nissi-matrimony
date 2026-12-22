import { useEffect, useState, type FormEvent } from 'react';
import {
  fetchAuditLog,
  normalizeApiError,
  type AuditEntry,
  type Page,
} from '../../services/api';
import { formatDate } from '../profiles/labels';
import { LoadError, Pagination } from '../shared/Pagination';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: Page<AuditEntry> };

/** Every staff decision and system erasure. Entries cannot be changed. */
export function AuditLog() {
  const [filters, setFilters] = useState({ action: '', target_id: '' });
  const [draft, setDraft] = useState(filters);
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  useEffect(() => {
    let isCurrent = true;
    fetchAuditLog(filters, page)
      .then(result => isCurrent && setState({ status: 'ready', page: result }))
      .catch(
        error =>
          isCurrent &&
          setState({ status: 'error', message: normalizeApiError(error).message }),
      );
    return () => {
      isCurrent = false;
    };
  }, [filters, page, attempt]);

  const search = (event: FormEvent) => {
    event.preventDefault();
    setState({ status: 'loading' });
    setFilters({ action: draft.action.trim(), target_id: draft.target_id.trim() });
    setPage(1);
  };

  return (
    <div className="profiles">
      <h1>Audit log</h1>
      <form className="profiles__filters" onSubmit={search}>
        <label className="profiles__field">
          Action
          <input
            value={draft.action}
            placeholder="e.g. member.suspended"
            onChange={event => setDraft({ ...draft, action: event.target.value })}
          />
        </label>
        <label className="profiles__field">
          Target ID
          <input
            value={draft.target_id}
            onChange={event => setDraft({ ...draft, target_id: event.target.value })}
          />
        </label>
        <button className="profiles__button" type="submit">
          Search
        </button>
      </form>

      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && (
        <LoadError
          message={state.message}
          onRetry={() => {
            setState({ status: 'loading' });
            setAttempt(a => a + 1);
          }}
        />
      )}
      {state.status === 'ready' && state.page.items.length === 0 && (
        <p className="profiles__muted">No entries.</p>
      )}
      {state.status === 'ready' && state.page.items.length > 0 && (
        <>
          <table className="profiles__table">
            <thead>
              <tr>
                <th>When</th>
                <th>Action</th>
                <th>Target</th>
                <th>By</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {state.page.items.map(entry => (
                <tr key={entry.id}>
                  <td>{formatDate(entry.created_at)}</td>
                  <td>{entry.action}</td>
                  <td>
                    {entry.target_type} {entry.target_id}
                  </td>
                  <td>{entry.actor_user_id ?? 'System'}</td>
                  <td>
                    {Object.keys(entry.details).length
                      ? JSON.stringify(entry.details)
                      : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination
            page={state.page.page}
            pageSize={state.page.pageSize}
            total={state.page.total}
            noun="entries"
            onChange={next => {
              setState({ status: 'loading' });
              setPage(next);
            }}
          />
        </>
      )}
    </div>
  );
}
