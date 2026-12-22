import { useState } from 'react';
import { EXPORTS_BY_ROLE, type StaffRole } from '../../auth/roles';
import { useStaffRoles } from '../../auth/useStaffAuth';
import { downloadExport, normalizeApiError, type ExportKind } from '../../services/api';
import '../profiles/Profiles.css';

const KINDS: { kind: ExportKind; label: string; about: string }[] = [
  {
    kind: 'members',
    label: 'Members',
    about: 'Account and profile status, membership and activity. No names or contact details.',
  },
  { kind: 'payments', label: 'Payments', about: 'Every payment with its invoice and refunds.' },
  { kind: 'reports', label: 'Reports', about: 'Profile and chat reports and how they were handled.' },
  { kind: 'audit', label: 'Audit log', about: 'Every staff action, with its reason.' },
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
      <h1>Exports</h1>
      <p className="profiles__muted">
        Files hold member data: keep them on work devices and delete them when done.
      </p>
      <div className="profiles__filters">
        <label className="profiles__field">
          From (optional)
          <input type="date" value={since} onChange={event => setSince(event.target.value)} />
        </label>
        <label className="profiles__field">
          Until (optional)
          <input type="date" value={until} onChange={event => setUntil(event.target.value)} />
        </label>
      </div>
      {kinds.length === 0 && <p className="profiles__muted">Your role has no exports.</p>}
      {kinds.map(item => (
        <div key={item.kind} className="profiles__card">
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
      {error && (
        <p className="profiles__error" role="alert">
          {error}
        </p>
      )}
      {done && <p className="profiles__success">{done}</p>}
    </div>
  );
}
