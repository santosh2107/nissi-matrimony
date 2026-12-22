import { useCallback, useEffect, useState } from 'react';
import { fetchPages, normalizeApiError, savePage, type AdminPage } from '../../services/api';
import { formatDate } from '../profiles/labels';
import { ConfirmButton } from '../shared/Confirm';
import { LoadError } from '../shared/Pagination';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; pages: AdminPage[] };

const NAMES: Record<string, string> = {
  about: 'About us',
  faq: 'FAQs',
  terms: 'Terms of use',
  privacy: 'Privacy policy',
  contact: 'Contact us',
};

/** The app's information pages. Each save is a new version and is audited. */
export function ContentPages() {
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const [slug, setSlug] = useState('about');

  const load = useCallback(() => {
    fetchPages()
      .then(pages => setState({ status: 'ready', pages }))
      .catch(error => setState({ status: 'error', message: normalizeApiError(error).message }));
  }, []);

  useEffect(load, [load]);

  const page = state.status === 'ready' ? state.pages.find(item => item.slug === slug) : undefined;

  return (
    <div className="profiles">
      <h1>App pages</h1>
      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && <LoadError message={state.message} onRetry={load} />}
      {state.status === 'ready' && (
        <div className="profiles__filters" role="tablist">
          {state.pages.map(item => (
            <button
              key={item.slug}
              role="tab"
              aria-selected={item.slug === slug}
              className={`profiles__filter ${item.slug === slug ? 'profiles__filter--active' : ''}`}
              onClick={() => setSlug(item.slug)}>
              {NAMES[item.slug] ?? item.slug}
              {!item.is_published && ' (draft)'}
            </button>
          ))}
        </div>
      )}
      {page && <PageEditor key={`${page.slug}-${page.version}`} page={page} onSaved={load} />}
    </div>
  );
}

function PageEditor({ page, onSaved }: { page: AdminPage; onSaved: () => void }) {
  const [title, setTitle] = useState(page.title || NAMES[page.slug] || '');
  const [body, setBody] = useState(page.body);
  const [published, setPublished] = useState(page.is_published);

  const save = async () => {
    if (!title.trim() || !body.trim()) {
      throw new Error('Write a title and the page text first');
    }
    try {
      await savePage(page.slug, { title: title.trim(), body, is_published: published });
    } catch (failure) {
      throw new Error(normalizeApiError(failure).message);
    }
    onSaved();
  };

  return (
    <div className="profiles__card">
      <p className="profiles__muted">
        {page.version === 0
          ? 'Not written yet.'
          : `Version ${page.version}, saved ${formatDate(page.updated_at)}.`}{' '}
        {page.is_published ? 'Shown in the app.' : 'Not shown in the app.'}
      </p>
      <label className="profiles__field">
        Title
        <input maxLength={120} value={title} onChange={event => setTitle(event.target.value)} />
      </label>
      <label className="profiles__field">
        Text (plain text; a blank line starts a new paragraph)
        <textarea rows={14} maxLength={50_000} value={body} onChange={event => setBody(event.target.value)} />
      </label>
      <label className="profiles__check">
        <input type="checkbox" checked={published} onChange={event => setPublished(event.target.checked)} />
        Show in the app
      </label>
      <div className="profiles__filters">
        <ConfirmButton
          label="Save page"
          message={
            published
              ? 'Members see this version in the app at once.'
              : 'The page is saved as a draft and hidden from the app.'
          }
          onConfirm={save}
        />
      </div>
    </div>
  );
}
