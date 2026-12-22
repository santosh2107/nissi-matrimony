import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  assignReport,
  fetchReport,
  fetchReportedMessages,
  normalizeApiError,
  reinstateMember,
  resolveReport,
  type ReportDetail,
  type ReportedMessage,
  type ReportKind,
  type ReportResolution,
} from '../../services/api';
import { formatDate, humanize } from '../profiles/labels';
import { LoadError } from '../shared/Pagination';
import { REPORT_STATUS_LABELS, RESOLUTION_LABELS } from './labels';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; report: ReportDetail };

const MIN_NOTE = 5;
const RESOLUTIONS: ReportResolution[] = ['dismiss', 'no_action', 'warn', 'suspend'];

export function ReportReview() {
  const { kind = 'profile', id = '' } = useParams();
  const reportKind = kind as ReportKind;
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);
  const [resolution, setResolution] = useState<ReportResolution>('no_action');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [messages, setMessages] = useState<ReportedMessage[] | null>(null);

  useEffect(() => {
    let isCurrent = true;
    fetchReport(reportKind, id)
      .then(report => isCurrent && setState({ status: 'ready', report }))
      .catch(
        error =>
          isCurrent &&
          setState({ status: 'error', message: normalizeApiError(error).message }),
      );
    return () => {
      isCurrent = false;
    };
  }, [reportKind, id, attempt]);

  const reload = () => {
    setState({ status: 'loading' });
    setAttempt(a => a + 1);
  };

  const run = async (request: () => Promise<ReportDetail | void>) => {
    setBusy(true);
    setActionError(null);
    try {
      const report = await request();
      if (report) {
        setState({ status: 'ready', report });
      } else {
        reload();
      }
      setNote('');
    } catch (error) {
      setActionError(normalizeApiError(error).message);
    } finally {
      setBusy(false);
    }
  };

  const showMessages = async () => {
    setActionError(null);
    try {
      setMessages(await fetchReportedMessages(id));
    } catch (error) {
      setActionError(normalizeApiError(error).message);
    }
  };

  if (state.status === 'loading') {
    return <p className="profiles__muted">Loading…</p>;
  }
  if (state.status === 'error') {
    return <LoadError message={state.message} onRetry={reload} />;
  }

  const { report } = state;
  const open = report.status === 'open';
  const suspended = report.reported.status === 'suspended';
  return (
    <div className="profiles">
      <Link to="/reports">← All reports</Link>
      <h1>
        {report.category.label}{' '}
        <span className="profiles__muted">{REPORT_STATUS_LABELS[report.status]}</span>
      </h1>
      <p>
        Filed {formatDate(report.created_at)} by{' '}
        {report.reporter.full_name ?? report.reporter.profile_id ?? 'a member'}
      </p>
      {report.details && <p className="profiles__notice">“{report.details}”</p>}

      <section className="profiles__card">
        <h2>Reported member</h2>
        <dl className="profiles__details">
          <div>
            <dt>Name</dt>
            <dd>{report.reported.full_name ?? '—'}</dd>
          </div>
          <div>
            <dt>Profile ID</dt>
            <dd>{report.reported.profile_id ?? '—'}</dd>
          </div>
          <div>
            <dt>Account</dt>
            <dd>{humanize(report.reported.status)}</dd>
          </div>
          <div>
            <dt>Members reporting now</dt>
            <dd>
              {report.open_reporters}
              {report.flagged ? ' (flagged)' : ''}
            </dd>
          </div>
        </dl>
        {suspended && (
          <ReinstateForm
            busy={busy}
            onReinstate={reason =>
              run(() => reinstateMember(report.reported.user_id, reason))
            }
          />
        )}
      </section>

      {open && (
        <section className="profiles__card profiles__decision" aria-label="Decision">
          <h2>Decision</h2>
          {!report.assigned_to_me && (
            <button
              className="profiles__button"
              disabled={busy}
              onClick={() => run(() => assignReport(reportKind, report.id))}>
              {report.assigned ? 'Take over this report' : 'Assign to me'}
            </button>
          )}
          <fieldset className="profiles__field">
            <legend>Outcome</legend>
            {RESOLUTIONS.map(option => (
              <label key={option}>
                <input
                  type="radio"
                  name="resolution"
                  value={option}
                  checked={resolution === option}
                  onChange={() => setResolution(option)}
                />{' '}
                {RESOLUTION_LABELS[option]}
              </label>
            ))}
          </fieldset>
          <label className="profiles__field">
            Note (kept for staff; the reason for a warning or suspension)
            <textarea
              value={note}
              maxLength={1000}
              rows={3}
              onChange={event => setNote(event.target.value)}
            />
          </label>
          <button
            className="profiles__button profiles__button--primary"
            disabled={busy || note.trim().length < MIN_NOTE}
            onClick={() =>
              run(() => resolveReport(reportKind, report.id, resolution, note.trim()))
            }>
            Save decision
          </button>
        </section>
      )}
      {actionError && (
        <p className="profiles__error" role="alert">
          {actionError}
        </p>
      )}
      {!open && report.resolution && (
        <p className="profiles__notice">
          {RESOLUTION_LABELS[report.resolution]} on {formatDate(report.handled_at)}:{' '}
          {report.resolution_note}
        </p>
      )}

      {report.kind === 'conversation' && (
        <section className="profiles__card">
          <h2>Conversation</h2>
          {messages === null ? (
            <>
              <p className="profiles__muted">
                Reading the messages is recorded in the audit log. Read them only
                when the report needs it.
              </p>
              <button className="profiles__button" onClick={showMessages}>
                Show recent messages
              </button>
            </>
          ) : (
            <ul className="profiles__history">
              {messages.length === 0 && <li>No messages.</li>}
              {messages.map(message => (
                <li key={message.seq}>
                  <strong>{message.from_reporter ? 'Reporter' : 'Reported member'}</strong>{' '}
                  ({formatDate(message.created_at)}):{' '}
                  {message.body ?? (message.has_attachment ? '[attachment]' : '')}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      <section className="profiles__card">
        <h2>Moderation history</h2>
        {report.member_history.length === 0 && (
          <p className="profiles__muted">No earlier actions.</p>
        )}
        <ul className="profiles__history">
          {report.member_history.map(action => (
            <li key={action.id}>
              {formatDate(action.created_at)}: {humanize(action.action)} — {action.reason}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function ReinstateForm({
  busy,
  onReinstate,
}: {
  busy: boolean;
  onReinstate: (reason: string) => void;
}) {
  const [reason, setReason] = useState('');
  return (
    <div className="profiles__decision">
      <label className="profiles__field">
        Reason for reinstating
        <textarea
          value={reason}
          maxLength={1000}
          rows={2}
          onChange={event => setReason(event.target.value)}
        />
      </label>
      <button
        className="profiles__button"
        disabled={busy || reason.trim().length < MIN_NOTE}
        onClick={() => onReinstate(reason.trim())}>
        Reinstate member
      </button>
    </div>
  );
}
