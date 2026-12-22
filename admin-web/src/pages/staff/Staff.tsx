import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { ALL_STAFF_ROLES, ROLE_LABELS, type StaffRole } from '../../auth/roles';
import { useStaffAuth } from '../../auth/useStaffAuth';
import {
  createStaff,
  fetchStaff,
  normalizeApiError,
  setStaffActive,
  setStaffRoles,
  type StaffAccount,
} from '../../services/api';
import { formatDate } from '../profiles/labels';
import { ConfirmButton } from '../shared/Confirm';
import { LoadError } from '../shared/Pagination';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; staff: StaffAccount[] };

const roleNames = (roles: string[]) =>
  roles.map(role => ROLE_LABELS[role as StaffRole] ?? role).join(', ');

function RolePicker(props: { value: string[]; onChange: (roles: string[]) => void }) {
  return (
    <div className="profiles__filters">
      {ALL_STAFF_ROLES.map(role => (
        <label key={role} className="profiles__check">
          <input
            type="checkbox"
            checked={props.value.includes(role)}
            onChange={event =>
              props.onChange(
                event.target.checked
                  ? [...props.value, role]
                  : props.value.filter(item => item !== role),
              )
            }
          />
          {ROLE_LABELS[role]}
        </label>
      ))}
    </div>
  );
}

const asError = (failure: unknown) => new Error(normalizeApiError(failure).message);

/** Staff accounts and their roles. Super admins only; every change is audited. */
export function Staff() {
  const { state: auth } = useStaffAuth();
  const myId = auth.status === 'signedIn' ? auth.user.id : '';
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  const load = useCallback(() => {
    fetchStaff()
      .then(staff => setState({ status: 'ready', staff }))
      .catch(error => setState({ status: 'error', message: normalizeApiError(error).message }));
  }, []);

  useEffect(load, [load]);

  return (
    <div className="profiles">
      <h1>Staff</h1>
      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && <LoadError message={state.message} onRetry={load} />}
      {state.status === 'ready' && state.staff.length === 0 && (
        <p className="profiles__muted">No staff accounts.</p>
      )}
      {state.status === 'ready' &&
        state.staff.map(account => (
          <StaffCard key={account.id} account={account} isMe={account.id === myId} onChanged={load} />
        ))}
      <NewStaff onCreated={load} />
    </div>
  );
}

function StaffCard(props: { account: StaffAccount; isMe: boolean; onChanged: () => void }) {
  const { account } = props;
  const [roles, setRoles] = useState<string[]>(account.roles);
  const [reason, setReason] = useState('');
  const active = account.status === 'active';
  const rolesChanged = [...roles].sort().join() !== [...account.roles].sort().join();

  const saveRoles = async () => {
    try {
      await setStaffRoles(account.id, roles);
    } catch (failure) {
      throw asError(failure);
    }
    props.onChanged();
  };

  const toggle = async () => {
    if (reason.trim().length < 3) {
      throw new Error('Write a reason of at least 3 characters first');
    }
    try {
      await setStaffActive(account.id, !active, reason.trim());
    } catch (failure) {
      throw asError(failure);
    }
    setReason('');
    props.onChanged();
  };

  return (
    <div className="profiles__card">
      <h2>
        {account.email ?? account.id} {props.isMe && <span className="profiles__muted">(you)</span>}
      </h2>
      <p className="profiles__muted">
        {active ? 'Active' : 'Deactivated'} · {roleNames(account.roles)} · last active{' '}
        {formatDate(account.last_active_at)}
      </p>
      {props.isMe ? (
        <p className="profiles__muted">Another super admin must change your own account.</p>
      ) : (
        <>
          <RolePicker value={roles} onChange={setRoles} />
          <div className="profiles__filters">
            <ConfirmButton
              label="Save roles"
              disabled={!rolesChanged || roles.length === 0}
              message={`Roles become: ${roleNames(roles)}. The change applies at their next request.`}
              onConfirm={saveRoles}
            />
          </div>
          <label className="profiles__field">
            Reason for {active ? 'deactivating' : 'activating'}
            <input value={reason} maxLength={500} onChange={event => setReason(event.target.value)} />
          </label>
          <div className="profiles__filters">
            <ConfirmButton
              danger={active}
              label={active ? 'Deactivate account' : 'Activate account'}
              message={
                active
                  ? 'They are signed out everywhere and cannot sign in until activated.'
                  : 'They can sign in again with their password.'
              }
              onConfirm={toggle}
            />
          </div>
        </>
      )}
    </div>
  );
}

function NewStaff({ onCreated }: { onCreated: () => void }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [roles, setRoles] = useState<string[]>(['support_staff']);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setCreated(null);
    try {
      const account = await createStaff({ email: email.trim(), password, roles });
      setEmail('');
      setPassword('');
      setCreated(`Created ${account.email}. Share the password with them privately.`);
      onCreated();
    } catch (failure) {
      setError(normalizeApiError(failure).message);
    }
  };

  return (
    <form className="profiles__card" onSubmit={submit}>
      <h2>New staff account</h2>
      <label className="profiles__field">
        Email
        <input type="email" required value={email} onChange={event => setEmail(event.target.value)} />
      </label>
      <label className="profiles__field">
        First password (at least 8 characters, a letter and a number)
        <input
          type="password"
          required
          minLength={8}
          autoComplete="new-password"
          value={password}
          onChange={event => setPassword(event.target.value)}
        />
      </label>
      <RolePicker value={roles} onChange={setRoles} />
      <button
        className="profiles__button profiles__button--primary"
        type="submit"
        disabled={roles.length === 0}>
        Create account
      </button>
      {error && (
        <p className="profiles__error" role="alert">
          {error}
        </p>
      )}
      {created && <p className="profiles__success">{created}</p>}
    </form>
  );
}
