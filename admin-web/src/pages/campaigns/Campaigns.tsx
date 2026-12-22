import { useCallback, useEffect, useState } from 'react';
import {
  campaignAudience,
  cancelCampaign,
  createCampaign,
  fetchCampaigns,
  normalizeApiError,
  type Campaign,
  type Page,
  type Segment,
} from '../../services/api';
import { formatDate, humanize } from '../profiles/labels';
import { ConfirmButton } from '../shared/Confirm';
import { LoadError, Pagination } from '../shared/Pagination';
import { describeSegment } from './segment';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: Page<Campaign> };

const asError = (failure: unknown) => new Error(normalizeApiError(failure).message);

/** Announcements to a group of members, by push and in the app. */
export function Campaigns() {
  const [page, setPage] = useState(1);
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  const load = useCallback(() => {
    fetchCampaigns(page)
      .then(result => setState({ status: 'ready', page: result }))
      .catch(error => setState({ status: 'error', message: normalizeApiError(error).message }));
  }, [page]);

  useEffect(load, [load]);

  const cancel = async (campaign: Campaign) => {
    try {
      await cancelCampaign(campaign.id);
    } catch (failure) {
      throw asError(failure);
    }
    load();
  };

  return (
    <div className="profiles">
      <h1>Campaigns</h1>
      <NewCampaign onCreated={load} />
      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && <LoadError message={state.message} onRetry={load} />}
      {state.status === 'ready' && state.page.items.length === 0 && (
        <p className="profiles__muted">No campaigns yet.</p>
      )}
      {state.status === 'ready' && state.page.items.length > 0 && (
        <>
          <table className="profiles__table">
            <thead>
              <tr>
                <th>Announcement</th>
                <th>Who</th>
                <th>Send at</th>
                <th>Status</th>
                <th>Reached</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {state.page.items.map(campaign => (
                <tr key={campaign.id}>
                  <td>
                    <strong>{campaign.title}</strong>
                    <br />
                    <span className="profiles__muted">{campaign.body}</span>
                  </td>
                  <td>{describeSegment(campaign.segment)}</td>
                  <td>{formatDate(campaign.scheduled_at)}</td>
                  <td>{humanize(campaign.status)}</td>
                  <td>{campaign.recipients}</td>
                  <td>
                    {(campaign.status === 'scheduled' || campaign.status === 'sending') && (
                      <ConfirmButton
                        danger
                        label="Cancel campaign"
                        message="No more members receive it. Members already told keep the notice."
                        onConfirm={() => cancel(campaign)}
                      />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination
            page={page}
            pageSize={state.page.pageSize}
            total={state.page.total}
            noun="campaigns"
            onChange={setPage}
          />
        </>
      )}
    </div>
  );
}

const NO_SEGMENT: Segment = { gender: null, membership: 'any', active_within_days: null, states: [] };

function NewCampaign({ onCreated }: { onCreated: () => void }) {
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  const [link, setLink] = useState('');
  const [when, setWhen] = useState('');
  const [segment, setSegment] = useState<Segment>(NO_SEGMENT);
  const [statesText, setStatesText] = useState('');
  const [audience, setAudience] = useState<number | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const fullSegment = (): Segment => ({
    ...segment,
    states: statesText
      .split(',')
      .map(item => item.trim())
      .filter(Boolean),
  });

  const count = async () => {
    try {
      setAudience(await campaignAudience(fullSegment()));
    } catch (failure) {
      throw asError(failure);
    }
  };

  const send = async () => {
    if (!title.trim() || !body.trim()) {
      throw new Error('Write a title and a message first');
    }
    try {
      await createCampaign({
        title: title.trim(),
        body: body.trim(),
        link: link.trim(),
        segment: fullSegment(),
        scheduled_at: when ? new Date(when).toISOString() : null,
      });
    } catch (failure) {
      throw asError(failure);
    }
    setTitle('');
    setBody('');
    setLink('');
    setWhen('');
    setAudience(null);
    setDone('Campaign saved. The notification worker sends it at the chosen time.');
    onCreated();
  };

  return (
    <div className="profiles__card">
      <h2>New announcement</h2>
      <p className="profiles__muted">
        Never put member names, phone numbers or other private details in an announcement.
      </p>
      <label className="profiles__field">
        Title
        <input maxLength={80} value={title} onChange={event => setTitle(event.target.value)} />
      </label>
      <label className="profiles__field">
        Message
        <textarea rows={2} maxLength={240} value={body} onChange={event => setBody(event.target.value)} />
      </label>
      <div className="profiles__filters">
        <label className="profiles__field">
          Opens in the app (optional, e.g. premium)
          <input maxLength={120} value={link} onChange={event => setLink(event.target.value)} />
        </label>
        <label className="profiles__field">
          Send at (empty: now)
          <input
            type="datetime-local"
            value={when}
            onChange={event => setWhen(event.target.value)}
          />
        </label>
      </div>
      <div className="profiles__filters">
        <label className="profiles__field">
          Gender
          <select
            value={segment.gender ?? ''}
            onChange={event =>
              setSegment({ ...segment, gender: (event.target.value || null) as Segment['gender'] })
            }>
            <option value="">Everyone</option>
            <option value="female">Women</option>
            <option value="male">Men</option>
          </select>
        </label>
        <label className="profiles__field">
          Membership
          <select
            value={segment.membership}
            onChange={event =>
              setSegment({ ...segment, membership: event.target.value as Segment['membership'] })
            }>
            <option value="any">Any</option>
            <option value="free">Free</option>
            <option value="premium">Premium</option>
          </select>
        </label>
        <label className="profiles__field">
          Active within days (optional)
          <input
            type="number"
            min={1}
            max={365}
            value={segment.active_within_days ?? ''}
            onChange={event =>
              setSegment({
                ...segment,
                active_within_days: event.target.value ? Number(event.target.value) : null,
              })
            }
          />
        </label>
      </div>
      <label className="profiles__field">
        States (optional, separated by commas)
        <input value={statesText} onChange={event => setStatesText(event.target.value)} />
      </label>
      <div className="profiles__filters">
        <ConfirmButton
          label="Count members"
          confirmLabel="Count"
          message={describeSegment(fullSegment())}
          onConfirm={count}
        />
        <ConfirmButton
          label="Send announcement"
          confirmLabel="Send"
          message={
            <>
              <strong>{title || 'Untitled'}</strong> goes to: {describeSegment(fullSegment())}
              {audience !== null && ` (${audience} members now)`},{' '}
              {when ? `at ${new Date(when).toLocaleString()}` : 'at once'}.
            </>
          }
          onConfirm={send}
        />
      </div>
      {audience !== null && <p>{audience} members match right now.</p>}
      {done && <p className="profiles__success">{done}</p>}
    </div>
  );
}
