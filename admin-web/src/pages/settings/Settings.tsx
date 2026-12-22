import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  fetchSettings,
  normalizeApiError,
  updateSettings,
  type PlatformSetting,
} from '../../services/api';
import { ConfirmButton } from '../shared/Confirm';
import { LoadError } from '../shared/Pagination';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; settings: PlatformSetting[] };

type Value = number | boolean | string;

const GROUPS: Record<string, string> = {
  matching: 'Matching',
  features: 'Features',
  app: 'App information',
};

/** Match weights, feature switches and app notices. Each change is audited. */
export function Settings() {
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const [draft, setDraft] = useState<Record<string, Value>>({});
  const [saved, setSaved] = useState(false);

  const load = useCallback(() => {
    fetchSettings()
      .then(settings => {
        setState({ status: 'ready', settings });
        setDraft({});
      })
      .catch(error => setState({ status: 'error', message: normalizeApiError(error).message }));
  }, []);

  useEffect(load, [load]);

  const groups = useMemo(() => {
    if (state.status !== 'ready') {
      return [];
    }
    const keys = [...new Set(state.settings.map(setting => setting.group))];
    return keys.map(group => ({
      group,
      settings: state.settings.filter(setting => setting.group === group),
    }));
  }, [state]);

  const changes = Object.keys(draft);

  const save = async () => {
    try {
      await updateSettings(draft);
    } catch (failure) {
      throw new Error(normalizeApiError(failure).message);
    }
    setSaved(true);
    load();
  };

  const field = (setting: PlatformSetting) => {
    const value = setting.key in draft ? draft[setting.key] : setting.value;
    const set = (next: Value) => {
      setSaved(false);
      setDraft(current => {
        const copy = { ...current };
        if (next === setting.value) {
          delete copy[setting.key];
        } else {
          copy[setting.key] = next;
        }
        return copy;
      });
    };
    if (setting.type === 'bool') {
      return (
        <label key={setting.key} className="profiles__check">
          <input type="checkbox" checked={Boolean(value)} onChange={event => set(event.target.checked)} />
          {setting.label}
        </label>
      );
    }
    const hint =
      setting.type === 'int'
        ? ` (${setting.minimum ?? ''}–${setting.maximum ?? ''}, default ${setting.default})`
        : setting.default
          ? ` (default ${setting.default})`
          : '';
    return (
      <label key={setting.key} className="profiles__field">
        {setting.label}
        {hint}
        <input
          type={setting.type === 'int' ? 'number' : 'text'}
          min={setting.minimum ?? undefined}
          max={setting.maximum ?? undefined}
          maxLength={setting.max_length ?? undefined}
          value={String(value)}
          onChange={event =>
            set(setting.type === 'int' ? Number(event.target.value) : event.target.value)
          }
        />
      </label>
    );
  };

  return (
    <div className="profiles">
      <h1>Settings</h1>
      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && <LoadError message={state.message} onRetry={load} />}
      {groups.map(({ group, settings }) => (
        <div key={group} className="profiles__card">
          <h2>{GROUPS[group] ?? group}</h2>
          {group === 'matching' && (
            <p className="profiles__muted">
              Weights decide how much each factor counts in a match score. Saving them refreshes
              every member’s recommendations.
            </p>
          )}
          {settings.map(field)}
        </div>
      ))}
      {state.status === 'ready' && (
        <div className="profiles__filters">
          <ConfirmButton
            label="Save settings"
            disabled={changes.length === 0}
            message={`Changes: ${changes.join(', ')}. They apply to every member at once.`}
            onConfirm={save}
          />
          <button className="profiles__button" disabled={changes.length === 0} onClick={() => setDraft({})}>
            Undo changes
          </button>
          {saved && <span className="profiles__success">Saved.</span>}
        </div>
      )}
    </div>
  );
}
