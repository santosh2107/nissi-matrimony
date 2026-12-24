import { useCallback, useEffect, useState } from 'react';
import {
  fetchTemplates,
  normalizeApiError,
  updateTemplate,
  type NoticeTemplate,
} from '../../services/api';
import { humanize } from '../profiles/labels';
import { ConfirmButton } from '../shared/Confirm';
import { LoadError } from '../shared/Pagination';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; templates: NoticeTemplate[] };

/** The wording of every notice the app sends. Only the listed placeholders may be used. */
export function Templates() {
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  const load = useCallback(() => {
    fetchTemplates()
      .then(templates => setState({ status: 'ready', templates }))
      .catch(error => setState({ status: 'error', message: normalizeApiError(error).message }));
  }, []);

  useEffect(load, [load]);

  return (
    <div className="profiles">
      <h1>Notice wording</h1>
      <p className="profiles__muted">
        Notices never name the other member or quote messages: keep wording general.
      </p>
      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && <LoadError message={state.message} onRetry={load} />}
      {state.status === 'ready' && (
        <div className="templates__grid">
          {state.templates.map(template => (
            <TemplateCard key={`${template.kind}-${template.updated_at}`} template={template} onSaved={load} />
          ))}
        </div>
      )}
    </div>
  );
}

function TemplateCard({ template, onSaved }: { template: NoticeTemplate; onSaved: () => void }) {
  const [title, setTitle] = useState(template.title);
  const [body, setBody] = useState(template.body);
  const [active, setActive] = useState(template.is_active);
  const changed = title !== template.title || body !== template.body || active !== template.is_active;

  const save = async () => {
    try {
      await updateTemplate(template.kind, { title, body, is_active: active });
    } catch (failure) {
      throw new Error(normalizeApiError(failure).message);
    }
    onSaved();
  };

  return (
    <div className="profiles__card">
      <h2>{humanize(template.kind)}</h2>
      <p className="profiles__muted">
        {template.placeholders.length
          ? `Placeholders: ${template.placeholders.map(name => `{${name}}`).join(', ')}`
          : 'No placeholders.'}{' '}
        Opens: {template.deep_link || 'nothing'}
      </p>
      <label className="profiles__field">
        Title
        <input maxLength={80} value={title} onChange={event => setTitle(event.target.value)} />
      </label>
      <label className="profiles__field">
        Text
        <textarea rows={2} maxLength={240} value={body} onChange={event => setBody(event.target.value)} />
      </label>
      <label className="profiles__check">
        <input type="checkbox" checked={active} onChange={event => setActive(event.target.checked)} />
        Sent to members
      </label>
      <div className="profiles__filters">
        <ConfirmButton
          label="Save wording"
          disabled={!changed}
          message="New notices of this kind use the new wording. Notices already sent keep theirs."
          onConfirm={save}
        />
      </div>
    </div>
  );
}
