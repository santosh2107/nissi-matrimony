import { useCallback, useEffect, useState, type FormEvent } from 'react';
import {
  createBanner,
  deleteBanner,
  fetchBanners,
  normalizeApiError,
  updateBanner,
  type AdminBanner,
  type BannerInput,
} from '../../services/api';
import { formatDate, humanize } from '../profiles/labels';
import { ConfirmButton } from '../shared/Confirm';
import { LoadError } from '../shared/Pagination';
import { toLocalInput } from '../shared/time';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; banners: AdminBanner[] };

const fromLocalInput = (value: string) => (value ? new Date(value).toISOString() : null);

const EMPTY: BannerInput = {
  title: '',
  body: '',
  link: null,
  link_label: null,
  audience: 'all',
  tone: 'info',
  starts_at: new Date().toISOString(),
  ends_at: null,
  is_active: true,
  sort_order: 0,
};

function inputOf(banner: AdminBanner): BannerInput {
  const { title, body, link, link_label, audience, tone, starts_at, ends_at, is_active, sort_order } =
    banner;
  return { title, body, link, link_label, audience, tone, starts_at, ends_at, is_active, sort_order };
}

/** Text banners on the app's home screen, shown between their start and end times. */
export function Banners() {
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const [editing, setEditing] = useState<AdminBanner | null>(null);

  const load = useCallback(() => {
    fetchBanners()
      .then(banners => setState({ status: 'ready', banners }))
      .catch(error => setState({ status: 'error', message: normalizeApiError(error).message }));
  }, []);

  useEffect(load, [load]);

  const remove = async (banner: AdminBanner) => {
    try {
      await deleteBanner(banner.id);
    } catch (failure) {
      throw new Error(normalizeApiError(failure).message);
    }
    load();
  };

  return (
    <div className="profiles">
      <h1>Banners</h1>
      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && <LoadError message={state.message} onRetry={load} />}
      {state.status === 'ready' && state.banners.length === 0 && (
        <p className="profiles__muted">No banners yet.</p>
      )}
      {state.status === 'ready' && state.banners.length > 0 && (
        <table className="profiles__table">
          <thead>
            <tr>
              <th>Banner</th>
              <th>Who sees it</th>
              <th>From</th>
              <th>Until</th>
              <th>State</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {state.banners.map(banner => (
              <tr key={banner.id}>
                <td>
                  <strong>{banner.title}</strong>
                  <br />
                  <span className="profiles__muted">{banner.body}</span>
                </td>
                <td>{humanize(banner.audience)}</td>
                <td>{formatDate(banner.starts_at)}</td>
                <td>{formatDate(banner.ends_at)}</td>
                <td>{humanize(banner.state)}</td>
                <td>
                  <div className="profiles__filters">
                    <button className="profiles__button" onClick={() => setEditing(banner)}>
                      Edit
                    </button>
                    <ConfirmButton
                      danger
                      label="Delete banner"
                      message={`“${banner.title}” is removed from the app at once.`}
                      onConfirm={() => remove(banner)}
                    />
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <BannerForm
        key={editing?.id ?? 'new'}
        banner={editing}
        onDone={() => {
          setEditing(null);
          load();
        }}
        onCancel={() => setEditing(null)}
      />
    </div>
  );
}

function BannerForm(props: {
  banner: AdminBanner | null;
  onDone: () => void;
  onCancel: () => void;
}) {
  const [form, setForm] = useState<BannerInput>(props.banner ? inputOf(props.banner) : EMPTY);
  const [error, setError] = useState<string | null>(null);
  const set = (patch: Partial<BannerInput>) => setForm({ ...form, ...patch });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    const input: BannerInput = {
      ...form,
      link: form.link?.trim() || null,
      link_label: form.link_label?.trim() || null,
    };
    try {
      if (props.banner) {
        await updateBanner(props.banner.id, input);
      } else {
        await createBanner(input);
      }
      setForm(EMPTY);
      props.onDone();
    } catch (failure) {
      setError(normalizeApiError(failure).message);
    }
  };

  return (
    <form className="profiles__card" onSubmit={submit}>
      <h2>{props.banner ? 'Edit banner' : 'New banner'}</h2>
      <label className="profiles__field">
        Title
        <input required maxLength={80} value={form.title} onChange={e => set({ title: e.target.value })} />
      </label>
      <label className="profiles__field">
        Text
        <textarea
          required
          rows={2}
          maxLength={240}
          value={form.body}
          onChange={e => set({ body: e.target.value })}
        />
      </label>
      <div className="profiles__filters">
        <label className="profiles__field">
          Opens in the app (optional, e.g. premium)
          <input value={form.link ?? ''} maxLength={120} onChange={e => set({ link: e.target.value })} />
        </label>
        <label className="profiles__field">
          Button text
          <input
            value={form.link_label ?? ''}
            maxLength={30}
            onChange={e => set({ link_label: e.target.value })}
          />
        </label>
      </div>
      <div className="profiles__filters">
        <label className="profiles__field">
          Who sees it
          <select
            value={form.audience}
            onChange={e => set({ audience: e.target.value as BannerInput['audience'] })}>
            <option value="all">Every member</option>
            <option value="free">Free members</option>
            <option value="premium">Premium members</option>
          </select>
        </label>
        <label className="profiles__field">
          Style
          <select value={form.tone} onChange={e => set({ tone: e.target.value as BannerInput['tone'] })}>
            <option value="info">Information</option>
            <option value="promo">Offer</option>
          </select>
        </label>
        <label className="profiles__field">
          Order
          <input
            type="number"
            min={0}
            max={1000}
            value={form.sort_order}
            onChange={e => set({ sort_order: Number(e.target.value) })}
          />
        </label>
      </div>
      <div className="profiles__filters">
        <label className="profiles__field">
          Show from
          <input
            type="datetime-local"
            required
            value={toLocalInput(form.starts_at)}
            onChange={e => set({ starts_at: fromLocalInput(e.target.value) ?? form.starts_at })}
          />
        </label>
        <label className="profiles__field">
          Until (optional)
          <input
            type="datetime-local"
            value={toLocalInput(form.ends_at)}
            onChange={e => set({ ends_at: fromLocalInput(e.target.value) })}
          />
        </label>
      </div>
      <label className="profiles__check">
        <input type="checkbox" checked={form.is_active} onChange={e => set({ is_active: e.target.checked })} />
        Switched on
      </label>
      <div className="profiles__filters">
        <button className="profiles__button profiles__button--primary" type="submit">
          {props.banner ? 'Save banner' : 'Add banner'}
        </button>
        {props.banner && (
          <button className="profiles__button" type="button" onClick={props.onCancel}>
            Cancel
          </button>
        )}
      </div>
      {error && (
        <p className="profiles__error" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
