import './Topbar.css';

interface TopbarProps {
  onToggleSidebar: () => void;
}

export function Topbar({ onToggleSidebar }: TopbarProps) {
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
      <div className="topbar__account">Admin</div>
    </header>
  );
}
