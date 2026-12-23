import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  fetchReviewQueue,
  mediaUrl,
  normalizeApiError,
  type ProfileStatus,
  type ReviewQueuePage,
} from '../../services/api';
import { formatDate, STATUS_LABELS } from './labels';
import { Avatar } from '../shared/Avatar';
import './Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: ReviewQueuePage };

const FILTERS: ProfileStatus[] = ['pending_approval', 'approved', 'rejected'];

export function ProfileQueue() {
  const [filter, setFilter] = useState<ProfileStatus>('pending_approval');
  const [page, setPage] = useState(1);
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  const load = (next: { filter?: ProfileStatus; page?: number; retry?: boolean }) => {
    const unchanged =
      (next.filter ?? filter) === filter && (next.page ?? page) === page;
    if (unchanged && !next.retry) {
      return; // Nothing new to fetch.
    }
    setState({ status: 'loading' });
    if (next.filter) {
      setFilter(next.filter);
    }
    if (next.page) {
      setPage(next.page);
    }
    if (next.retry) {
      setAttempt(a => a + 1);
    }
  };

  useEffect(() => {
    let isCurrent = true;
    fetchReviewQueue(filter, page)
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

  return (
    <div className="profiles">
      <h1>Profiles</h1>
      <div className="profiles__filters" role="tablist" aria-label="Status">
        {FILTERS.map(status => (
          <button
            key={status}
            role="tab"
            aria-selected={filter === status}
            className={`profiles__filter ${filter === status ? 'profiles__filter--active' : ''}`}
            onClick={() => load({ filter: status, page: 1 })}>
            {STATUS_LABELS[status]}
          </button>
        ))}
      </div>

      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && (
        <div className="profiles__notice profiles__notice--error" role="alert">
          <p>{state.message}</p>
          <button className="profiles__button" onClick={() => load({ retry: true })}>
            Try again
          </button>
        </div>
      )}
      {state.status === 'ready' && state.page.items.length === 0 && (
        <p className="profiles__muted">No profiles here.</p>
      )}
      {state.status === 'ready' && state.page.items.length > 0 && (
        <>
          <table className="profiles__table">
            <thead>
              <tr>
                <th>Photo</th>
                <th>Profile ID</th>
                <th>Name</th>
                <th>Age</th>
                <th>Gender</th>
                <th>City</th>
                <th>Submitted</th>
              </tr>
            </thead>
            <tbody>
              {state.page.items.map(item => (
                <tr key={item.id}>
                  <td>
                    {item.thumbnail_url ? (
                      <img
                        className="profiles__thumbnail"
                        src={mediaUrl(item.thumbnail_url)}
                        alt=""
                      />
                    ) : (
                      <Avatar gender={item.gender} />
                    )}
                  </td>
                  <td>
                    <Link to={`/profiles/${item.id}`}>{item.profile_id}</Link>
                  </td>
                  <td>{item.full_name ?? '—'}</td>
                  <td>{item.age ?? '—'}</td>
                  <td className="profiles__capitalize">{item.gender ?? '—'}</td>
                  <td>{item.city ?? '—'}</td>
                  <td>{formatDate(item.submitted_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination
            page={state.page.page}
            pageSize={state.page.pageSize}
            total={state.page.total}
            onChange={next => load({ page: next })}
          />
        </>
      )}
    </div>
  );
}

function Pagination(props: {
  page: number;
  pageSize: number;
  total: number;
  onChange: (page: number) => void;
}) {
  const pages = Math.max(Math.ceil(props.total / props.pageSize), 1);
  return (
    <div className="profiles__pagination">
      <button
        className="profiles__button"
        disabled={props.page <= 1}
        onClick={() => props.onChange(props.page - 1)}>
        Previous
      </button>
      <span>
        Page {props.page} of {pages} ({props.total} profiles)
      </span>
      <button
        className="profiles__button"
        disabled={props.page >= pages}
        onClick={() => props.onChange(props.page + 1)}>
        Next
      </button>
    </div>
  );
}
