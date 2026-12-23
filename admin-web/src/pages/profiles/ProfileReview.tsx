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
import { Avatar } from '../shared/Avatar';
import './Profiles.css';
import './ProfileReview.css';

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
  const mainPhoto = profile.photos.find(photo => photo.is_primary) ?? profile.photos[0];
  // The few facts a reviewer reads first, shown as chips under the name.
  const facts = [
    profile.age != null ? `${profile.age} yrs` : null,
    profile.gender ? humanize(profile.gender) : null,
    profile.height_cm != null ? `${profile.height_cm} cm` : null,
    profile.religion ? humanize(profile.religion) : null,
    [profile.city, profile.state].filter(Boolean).join(', ') || null,
  ].filter((fact): fact is string => Boolean(fact));

  return (
    <div className="profiles review">
      <Link to="/profiles" className="review__back">
        ← All profiles
      </Link>

      <header className="review__hero">
        <div className="review__portrait">
          {mainPhoto ? (
            <img src={mediaUrl(mainPhoto.url)} alt="Main photo" />
          ) : (
            <Avatar gender={profile.gender} size={112} />
          )}
        </div>
        <div className="review__identity">
          <h1>
            {profile.full_name ?? 'Unnamed'} <span className="profiles__muted">{profile.profile_id}</span>
          </h1>
          {facts.length > 0 && (
            <ul className="review__facts">
              {facts.map(fact => (
                <li key={fact}>{fact}</li>
              ))}
            </ul>
          )}
          <p className="review__meta">
            <strong className={`review__status review__status--${profile.status}`}>
              {STATUS_LABELS[profile.status]}
            </strong>
            {profile.submitted_at && (
              <span className="profiles__muted">Submitted {formatDate(profile.submitted_at)}</span>
            )}
          </p>
        </div>
        <div className="review__completion">
          <span className="profiles__muted">Profile complete</span>
          <strong>{profile.completion}%</strong>
          <div
            className="review__meter"
            role="meter"
            aria-label="Profile complete"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={profile.completion}>
            <span style={{ width: `${profile.completion}%` }} />
          </div>
        </div>
      </header>

      {profile.rejection_reason && (
        <p className="profiles__notice">Rejection reason: {profile.rejection_reason}</p>
      )}

      <div className="review__layout">
        <div className="review__main">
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
        </div>

        <aside className="review__side">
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
            <h2>History</h2>
            {profile.status_history.length === 0 && (
              <p className="profiles__muted">No status changes yet.</p>
            )}
            <ol className="review__timeline">
              {profile.status_history.map(change => (
                <li key={change.created_at + change.to_status}>
                  <strong>
                    {change.from_status ? STATUS_LABELS[change.from_status] : 'New'} →{' '}
                    {STATUS_LABELS[change.to_status]}
                  </strong>
                  <span className="profiles__muted">{formatDate(change.created_at)}</span>
                  {change.reason && <span>{change.reason}</span>}
                </li>
              ))}
            </ol>
          </section>
        </aside>
      </div>
    </div>
  );
}
