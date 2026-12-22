import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  approveVerification,
  assignVerification,
  fetchVerification,
  mediaUrl,
  normalizeApiError,
  rejectVerification,
  type VerificationReview as Review,
} from '../../services/api';
import { formatDate, humanize } from '../profiles/labels';
import { LoadError } from '../shared/Pagination';
import { VERIFICATION_LABELS } from './labels';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; review: Review };

const MIN_REASON = 5;

export function VerificationReview() {
  const { id = '' } = useParams();
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    let isCurrent = true;
    fetchVerification(id)
      .then(review => isCurrent && setState({ status: 'ready', review }))
      .catch(
        error =>
          isCurrent &&
          setState({ status: 'error', message: normalizeApiError(error).message }),
      );
    return () => {
      isCurrent = false;
    };
  }, [id, attempt]);

  const reload = () => {
    setState({ status: 'loading' });
    setAttempt(a => a + 1);
  };

  const act = async (request: () => Promise<Review>) => {
    setBusy(true);
    setActionError(null);
    try {
      setState({ status: 'ready', review: await request() });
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
    return <LoadError message={state.message} onRetry={reload} />;
  }

  const { review } = state;
  const pending = review.status === 'pending';
  return (
    <div className="profiles">
      <Link to="/verification">← All requests</Link>
      <h1>
        {review.member.full_name ?? 'Unnamed member'}{' '}
        <span className="profiles__muted">{review.member.profile_id ?? ''}</span>
      </h1>
      <p>
        <strong>{VERIFICATION_LABELS[review.status]}</strong> ·{' '}
        {humanize(review.document_type)} · Submitted {formatDate(review.submitted_at)}
      </p>
      <p className="profiles__muted">
        Mobile {review.member.phone_verified ? 'verified' : 'not verified'} · Email{' '}
        {review.member.email_verified ? 'verified' : 'not verified'} · Account{' '}
        {humanize(review.member.status)}
      </p>
      {review.rejection_reason && (
        <p className="profiles__notice">Rejection reason: {review.rejection_reason}</p>
      )}

      {pending && (
        <section className="profiles__card profiles__decision" aria-label="Decision">
          <h2>Decision</h2>
          <p className="profiles__muted">
            Check that the document is genuine, readable and matches the profile.
            Never copy or download it.
          </p>
          {!review.assigned_to_me && (
            <button
              className="profiles__button"
              disabled={busy}
              onClick={() => act(() => assignVerification(review.id))}>
              {review.assigned ? 'Take over this request' : 'Assign to me'}
            </button>
          )}
          <button
            className="profiles__button profiles__button--primary"
            disabled={busy}
            onClick={() => act(() => approveVerification(review.id))}>
            Approve identity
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
            onClick={() => act(() => rejectVerification(review.id, reason.trim()))}>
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
        <h2>Document</h2>
        {review.documents_purged_at && (
          <p className="profiles__muted">
            Deleted under the retention rules on {formatDate(review.documents_purged_at)}.
          </p>
        )}
        {!review.documents_purged_at && (
          <p className="profiles__muted">
            Links expire in a few minutes.{' '}
            <button className="profiles__button" onClick={reload}>
              Refresh links
            </button>
          </p>
        )}
        <div className="profiles__photos">
          {review.documents.map(document => (
            <figure key={document.id}>
              {document.content_type === 'application/pdf' ? (
                <a href={mediaUrl(document.url)} target="_blank" rel="noreferrer">
                  Open PDF ({document.side})
                </a>
              ) : (
                <img
                  src={mediaUrl(document.url)}
                  alt={`Document ${document.side}`}
                  referrerPolicy="no-referrer"
                />
              )}
              <figcaption>{humanize(document.side)}</figcaption>
            </figure>
          ))}
        </div>
      </section>

      {review.previous_requests.length > 0 && (
        <section className="profiles__card">
          <h2>Earlier requests</h2>
          <ul className="profiles__history">
            {review.previous_requests.map(past => (
              <li key={past.id}>
                {formatDate(past.submitted_at)}: {humanize(past.document_type)} —{' '}
                {VERIFICATION_LABELS[past.status]}
                {past.rejection_reason ? ` (${past.rejection_reason})` : ''}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
