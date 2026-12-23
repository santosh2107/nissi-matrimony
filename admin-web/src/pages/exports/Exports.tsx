import { useState } from 'react';
import { EXPORTS_BY_ROLE, type StaffRole } from '../../auth/roles';
import { useStaffRoles } from '../../auth/useStaffAuth';
import { downloadExport, normalizeApiError, type ExportKind } from '../../services/api';
import { NavIcon } from '../../layouts/NavIcon';
import '../profiles/Profiles.css';
import './Exports.css';

/** Each export, with the sidebar icon of the page its rows come from. */
const KINDS: { kind: ExportKind; label: string; about: string; icon: string }[] = [
  {
    kind: 'members',
    label: 'Members',
    about: 'Account and profile status, membership and activity. No names or contact details.',
    icon: '/members',
  },
  {
    kind: 'payments',
    label: 'Payments',
    about: 'Every payment with its invoice and refunds.',
    icon: '/payments',
  },
  {
    kind: 'reports',
    label: 'Reports',
    about: 'Profile and chat reports and how they were handled.',
    icon: '/reports',
  },
  { kind: 'audit', label: 'Audit log', about: 'Every staff action, with its reason.', icon: '/audit-log' },
];

function save(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

/** CSV downloads. The API checks each kind's permission and records every export. */
export function Exports() {
  const roles = useStaffRoles();
  const allowed = new Set(roles.flatMap(role => EXPORTS_BY_ROLE[role as StaffRole] ?? []));
  const [since, setSince] = useState('');
  const [until, setUntil] = useState('');
  const [busy, setBusy] = useState<ExportKind | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const download = async (kind: ExportKind) => {
    setBusy(kind);
    setError(null);
    setDone(null);
    try {
      const file = await downloadExport(kind, { since, until });
      save(file.blob, file.filename);
      setDone(`Downloaded ${file.filename}.`);
    } catch (failure) {
      setError(normalizeApiError(failure).message);
    } finally {
      setBusy(null);
    }
  };

  const kinds = KINDS.filter(item => allowed.has(item.kind));

  return (
    <div className="profiles">
      <div className="exports__header">
        <div>
          <h1>Exports</h1>
          <p className="profiles__muted">
            Files hold member data: keep them on work devices and delete them when done.
          </p>
        </div>
        <div className="profiles__filters exports__dates">
        <label className="profiles__field">
          From (optional)
          <input type="date" value={since} onChange={event => setSince(event.target.value)} />
        </label>
        <label className="profiles__field">
          Until (optional)
          <input type="date" value={until} onChange={event => setUntil(event.target.value)} />
        </label>
        </div>
      </div>
      {kinds.length === 0 && <p className="profiles__muted">Your role has no exports.</p>}
      <div className="exports__grid">
        {kinds.map(item => (
          <div key={item.kind} className="exports__tile">
            <span className="exports__icon">
              <NavIcon to={item.icon} />
            </span>
            <h2>{item.label}</h2>
            <p className="profiles__muted">{item.about}</p>
            <button
              className="profiles__button profiles__button--primary"
              disabled={busy !== null}
              onClick={() => download(item.kind)}>
              {busy === item.kind ? 'Preparing…' : 'Download CSV'}
            </button>
          </div>
        ))}
      </div>
      {error && (
        <p className="profiles__error" role="alert">
          {error}
        </p>
      )}
      {done && <p className="profiles__success">{done}</p>}
    </div>
  );
}
