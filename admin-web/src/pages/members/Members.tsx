import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import {
  fetchUsers,
  normalizeApiError,
  type AdminUser,
  type Page,
  type UserFilters,
} from '../../services/api';
import { formatDate, humanize } from '../profiles/labels';
import { LoadError, Pagination } from '../shared/Pagination';
import { StatusPill } from '../shared/StatusPill';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: Page<AdminUser> };

/** Search every account by email, phone, name, profile number or account id. */
export function Members() {
  const [draft, setDraft] = useState<UserFilters>({ q: '', status: '', kind: 'member' });
  const [filters, setFilters] = useState<UserFilters>(draft);
  const [page, setPage] = useState(1);
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  const load = useCallback(() => {
    fetchUsers(filters, page)
      .then(result => setState({ status: 'ready', page: result }))
      .catch(error => setState({ status: 'error', message: normalizeApiError(error).message }));
  }, [filters, page]);

  useEffect(load, [load]);

  const search = (event: FormEvent) => {
    event.preventDefault();
    setState({ status: 'loading' });
    setPage(1);
    setFilters({ ...draft, q: draft.q?.trim() });
  };

  return (
    <div className="profiles">
      <h1>Members</h1>
      <form className="profiles__filters" onSubmit={search} role="search">
        <label className="profiles__field profiles__field--wide">
          Search
          <input
            value={draft.q}
            placeholder="Email, phone, name or profile ID"
            maxLength={100}
            onChange={event => setDraft({ ...draft, q: event.target.value })}
          />
        </label>
        <label className="profiles__field">
          Account
          <select
            value={draft.kind}
            onChange={event =>
              setDraft({ ...draft, kind: event.target.value as UserFilters['kind'] })
            }>
            <option value="member">Members</option>
            <option value="staff">Staff</option>
            <option value="">Everyone</option>
          </select>
        </label>
        <label className="profiles__field">
          Status
          <select
            value={draft.status}
            onChange={event =>
              setDraft({ ...draft, status: event.target.value as UserFilters['status'] })
            }>
            <option value="">Any</option>
            <option value="active">Active</option>
            <option value="suspended">Suspended</option>
            <option value="deletion_requested">Deleted</option>
          </select>
        </label>
        <button className="profiles__button profiles__button--primary" type="submit">
          Search
        </button>
      </form>

      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && (
        <LoadError
          message={state.message}
          onRetry={() => {
            setState({ status: 'loading' });
            load();
          }}
        />
      )}
      {state.status === 'ready' && state.page.items.length === 0 && (
        <p className="profiles__muted">No accounts match.</p>
      )}
      {state.status === 'ready' && state.page.items.length > 0 && (
        <>
          <table className="profiles__table">
            <thead>
              <tr>
                <th>Profile</th>
                <th>Name</th>
                <th>Contact</th>
                <th>Account</th>
                <th>Profile status</th>
                <th>Last active</th>
              </tr>
            </thead>
            <tbody>
              {state.page.items.map(user => (
                <tr key={user.id}>
                  <td>
                    <Link to={`/members/${user.id}`}>{user.profile_id ?? 'Open'}</Link>
                  </td>
                  <td>
                    {user.full_name ?? '—'}
                    {user.premium && ' · Premium'}
                    {user.id_verified && ' · Verified'}
                  </td>
                  <td>{user.email ?? user.phone ?? '—'}</td>
                  <td>
                    <StatusPill value={user.status} label={humanize(user.status)} />
                    {user.roles.some(role => role !== 'member') &&
                      ` (${user.roles.map(humanize).join(', ')})`}
                  </td>
                  <td>
                    <StatusPill value={user.profile_status} label={humanize(user.profile_status)} />
                  </td>
                  <td>{formatDate(user.last_active_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination
            page={page}
            pageSize={state.page.pageSize}
            total={state.page.total}
            noun="accounts"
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
