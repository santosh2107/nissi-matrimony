import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { hasAnyRole, MODERATOR_ROLES, REVIEWER_ROLES } from '../../auth/roles';
import { useStaffRoles } from '../../auth/useStaffAuth';
import {
  fetchUser,
  moderateMember,
  normalizeApiError,
  type AdminUserDetail,
  type MemberAction,
} from '../../services/api';
import { formatDate, humanize } from '../profiles/labels';
import { ConfirmButton } from '../shared/Confirm';
import { LoadError } from '../shared/Pagination';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; user: AdminUserDetail };

const ACTION_TEXT: Record<MemberAction, string> = {
  warn: 'The warning is recorded on the account and in the audit log.',
  suspend: 'The member is signed out everywhere and hidden from every other member.',
  reinstate: 'The member can sign in again and is shown to other members.',
};

/** One account: membership, reports and, for moderators, warn, suspend or reinstate. */
export function MemberDetail() {
  const { id = '' } = useParams();
  const roles = useStaffRoles();
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const [reason, setReason] = useState('');
  const [done, setDone] = useState<string | null>(null);

  const load = useCallback(() => {
    fetchUser(id)
      .then(user => setState({ status: 'ready', user }))
      .catch(error => setState({ status: 'error', message: normalizeApiError(error).message }));
  }, [id]);

  useEffect(load, [load]);

  if (state.status === 'loading') {
    return <p className="profiles__muted">Loading…</p>;
  }
  if (state.status === 'error') {
    return <LoadError message={state.message} onRetry={load} />;
  }
  const { user } = state;
  const isMember = user.roles.includes('member');

  const act = async (action: MemberAction) => {
    if (reason.trim().length < 3) {
      throw new Error('Write a reason of at least 3 characters first');
    }
    try {
      await moderateMember(user.id, action, reason.trim());
    } catch (failure) {
      throw new Error(normalizeApiError(failure).message);
    }
    setReason('');
    setDone(`${humanize(action)} recorded.`);
    load();
  };

  return (
    <div className="profiles">
      <p>
        <Link to="/members">← Members</Link>
      </p>
      <h1>{user.full_name ?? user.email ?? user.phone ?? 'Account'}</h1>
      <div className="profiles__card">
        <dl className="profiles__details">
          <dt>Profile ID</dt>
          <dd>{user.profile_id ?? '—'}</dd>
          <dt>Email</dt>
          <dd>{user.email ?? '—'}</dd>
          <dt>Phone</dt>
          <dd>{user.phone ?? '—'}</dd>
          <dt>Account</dt>
          <dd>
            {humanize(user.status)} · {user.roles.map(humanize).join(', ')}
          </dd>
          <dt>Profile</dt>
          <dd>{humanize(user.profile_status)}</dd>
          <dt>ID verified</dt>
          <dd>{user.id_verified ? 'Yes' : 'No'}</dd>
          <dt>Membership</dt>
          <dd>
            {user.plan_name ? `${user.plan_name} until ${formatDate(user.plan_ends_at)}` : 'Free'}
          </dd>
          <dt>Payments</dt>
          <dd>{user.payments}</dd>
          <dt>Open reports against</dt>
          <dd>{user.open_reports_against}</dd>
          <dt>Joined</dt>
          <dd>{formatDate(user.created_at)}</dd>
          <dt>Last active</dt>
          <dd>{formatDate(user.last_active_at)}</dd>
        </dl>
        {user.profile_uuid && hasAnyRole(roles, REVIEWER_ROLES) && (
          <Link to={`/profiles/${user.profile_uuid}`}>Open the profile review</Link>
        )}
      </div>

      {isMember && hasAnyRole(roles, MODERATOR_ROLES) && user.status !== 'deletion_requested' && (
        <div className="profiles__card">
          <h2>Moderation</h2>
          <label className="profiles__field">
            Reason (recorded in the audit log)
            <textarea
              rows={2}
              maxLength={500}
              value={reason}
              onChange={event => setReason(event.target.value)}
            />
          </label>
          <div className="profiles__filters">
            <ConfirmButton
              label="Warn member"
              message={ACTION_TEXT.warn}
              onConfirm={() => act('warn')}
            />
            {user.status === 'active' && (
              <ConfirmButton
                danger
                label="Suspend member"
                message={ACTION_TEXT.suspend}
                onConfirm={() => act('suspend')}
              />
            )}
            {user.status === 'suspended' && (
              <ConfirmButton
                label="Reinstate member"
                message={ACTION_TEXT.reinstate}
                onConfirm={() => act('reinstate')}
              />
            )}
          </div>
          {done && <p className="profiles__success">{done}</p>}
        </div>
      )}
    </div>
  );
}
