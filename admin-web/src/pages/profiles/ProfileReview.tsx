import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  approveProfile,
  fetchReviewProfile,
  mediaUrl,
  normalizeApiError,
  rejectProfile,
  type ReviewProfile,
} from '../../services/api';
import { formatDate, humanize, STATUS_LABELS } from './labels';
import './Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; profile: ReviewProfile };

const MIN_REASON = 5;

export function ProfileReview() {
  const { id = '' } = useParams();
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    let isCurrent = true;
    fetchReviewProfile(id)
      .then(profile => isCurrent && setState({ status: 'ready', profile }))
      .catch(
        error =>
          isCurrent &&
          setState({ status: 'error', message: normalizeApiError(error).message }),
      );
    return () => {
      isCurrent = false;
    };
  }, [id, attempt]);

  const act = async (request: () => Promise<ReviewProfile>) => {
    setBusy(true);
    setActionError(null);
    try {
      setState({ status: 'ready', profile: await request() });
      setReason('');
    } catch (error) {
      setActionError(normalizeApiError(error).message);
    } finally {
      setBusy(false);
    }
  };

  if (state.status === 'loading') {
    return <p className="profiles__muted">Loading…</p>;
  }
  if (state.status === 'error') {
    return (
      <div className="profiles__notice profiles__notice--error" role="alert">
        <p>{state.message}</p>
        <button className="profiles__button" onClick={() => {
            setState({ status: 'loading' });
            setAttempt(a => a + 1);
          }}>
          Try again
        </button>
      </div>
    );
  }

  const { profile } = state;
  const pending = profile.status === 'pending_approval';
  const details: [string, string | number | string[] | null][] = [
    ['Age', profile.age],
    ['Gender', profile.gender],
    ['Profile created by', profile.profile_created_by],
    ['Marital status', profile.marital_status],
    ['Height (cm)', profile.height_cm],
    ['Mother tongue', profile.mother_tongue],
    ['Religion', profile.religion],
    ['Community', profile.community],
    ['Location', [profile.city, profile.state, profile.country].filter(Boolean).join(', ')],
  ];
  const sections = {
    Education: profile.education,
    Profession: profile.profession,
    Family: profile.family,
    Lifestyle: profile.lifestyle,
  };

  return (
    <div className="profiles">
      <Link to="/profiles">← All profiles</Link>
      <h1>
        {profile.full_name ?? 'Unnamed'} <span className="profiles__muted">{profile.profile_id}</span>
      </h1>
      <p>
        <strong>{STATUS_LABELS[profile.status]}</strong> · Submitted{' '}
        {formatDate(profile.submitted_at)} · {profile.completion}% complete
      </p>
      {profile.rejection_reason && (
        <p className="profiles__notice">Rejection reason: {profile.rejection_reason}</p>
      )}

      {pending && (
        <section className="profiles__card profiles__decision" aria-label="Decision">
          <h2>Decision</h2>
          <p className="profiles__muted">
            Check the text and every photo for contact details, offensive content
            and photos that do not show the member.
          </p>
          <button
            className="profiles__button profiles__button--primary"
            disabled={busy}
            onClick={() => act(() => approveProfile(profile.id))}>
            Approve profile and photos
          </button>
          <label className="profiles__field">
            Reason for rejection (shown to the member)
            <textarea
              value={reason}
              maxLength={500}
              rows={3}
              onChange={event => setReason(event.target.value)}
            />
          </label>
          <button
            className="profiles__button"
            disabled={busy || reason.trim().length < MIN_REASON}
            onClick={() => act(() => rejectProfile(profile.id, reason.trim()))}>
            Reject
          </button>
          {actionError && (
            <p className="profiles__error" role="alert">
              {actionError}
            </p>
          )}
        </section>
      )}

      <section className="profiles__card">
        <h2>Photos</h2>
        {profile.photos.length === 0 && <p className="profiles__muted">No photos.</p>}
        <div className="profiles__photos">
          {profile.photos.map(photo => (
            <figure key={photo.id}>
              <img src={mediaUrl(photo.url)} alt="Member photo" />
              <figcaption>
                {photo.is_primary ? 'Main · ' : ''}
                {photo.status === 'pending' ? 'Not yet approved' : 'Approved'}
              </figcaption>
            </figure>
          ))}
        </div>
      </section>

      <section className="profiles__card">
        <h2>About</h2>
        <p className="profiles__about">{profile.about_me ?? '—'}</p>
        <dl className="profiles__details">
          {details.map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{humanize(value)}</dd>
            </div>
          ))}
        </dl>
      </section>

      {Object.entries(sections).map(([title, section]) => (
        <section key={title} className="profiles__card">
          <h2>{title}</h2>
          <dl className="profiles__details">
            {Object.entries(section).map(([label, value]) => (
              <div key={label}>
                <dt>{humanize(label)}</dt>
                <dd>{humanize(value)}</dd>
              </div>
            ))}
          </dl>
        </section>
      ))}

      <section className="profiles__card">
        <h2>History</h2>
        <ul className="profiles__history">
          {profile.status_history.map(change => (
            <li key={change.created_at + change.to_status}>
              {formatDate(change.created_at)}: {change.from_status ? STATUS_LABELS[change.from_status] : 'New'} →{' '}
              {STATUS_LABELS[change.to_status]}
              {change.reason ? ` (${change.reason})` : ''}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
