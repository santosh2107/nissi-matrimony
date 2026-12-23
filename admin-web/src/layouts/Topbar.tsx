import { useState } from 'react';
import { useStaffAuth } from '../auth/useStaffAuth';
import './Topbar.css';

interface TopbarProps {
  onToggleSidebar: () => void;
}

export function Topbar({ onToggleSidebar }: TopbarProps) {
  const { state, signOut } = useStaffAuth();
  const [hasFailed, setFailed] = useState(false);
  const email = state.status === 'signedIn' ? state.user.email : null;

  return (
    <header className="topbar">
      <button
        type="button"
        className="topbar__menu-button"
        aria-label="Toggle navigation"
        onClick={onToggleSidebar}>
        ☰
      </button>
      <div className="topbar__title">Admin Panel</div>
      {hasFailed && <div role="alert">Sign out failed. Try again.</div>}
      {email && (
        <div className="topbar__account">
          <span className="topbar__avatar" aria-hidden="true">
            {email.charAt(0).toUpperCase()}
          </span>
          <span>{email}</span>
        </div>
      )}
      <button
        type="button"
        className="topbar__sign-out"
        onClick={() => {
          setFailed(false);
          signOut().catch(() => setFailed(true));
        }}>
        Sign out
      </button>
    </header>
  );
}
