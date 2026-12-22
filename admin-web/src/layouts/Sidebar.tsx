import { NavLink } from "react-router-dom";
import logo from "../assets/logo.png";
import {
  AUDITOR_ROLES,
  FINANCE_ROLES,
  hasAnyRole,
  MODERATOR_ROLES,
  REVIEWER_ROLES,
  type StaffRole,
} from "../auth/roles";
import { useStaffAuth } from "../auth/useStaffAuth";
import "./Sidebar.css";

interface NavItem {
  label: string;
  to: string;
  /** Roles that see the item; every staff member sees items without one. */
  roles?: StaffRole[];
}

const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", to: "/" },
  { label: "Profiles", to: "/profiles", roles: REVIEWER_ROLES },
  { label: "Verification", to: "/verification", roles: REVIEWER_ROLES },
  { label: "Reports", to: "/reports", roles: MODERATOR_ROLES },
  { label: "Audit log", to: "/audit-log", roles: AUDITOR_ROLES },
  { label: "Plans", to: "/plans", roles: FINANCE_ROLES },
  { label: "Payments", to: "/payments", roles: FINANCE_ROLES },
  { label: "Coupons", to: "/coupons", roles: FINANCE_ROLES },
  { label: "Settings", to: "/settings" },
];

interface SidebarProps {
  isOpen: boolean;
  onNavigate: () => void;
}

export function Sidebar({ isOpen, onNavigate }: SidebarProps) {
  const { state } = useStaffAuth();
  const roles = state.status === "signedIn" ? state.user.roles : [];
  return (
    <aside className={`sidebar ${isOpen ? "sidebar--open" : ""}`}>
      <div className="sidebar__brand">
        <img src={logo} alt="Nissi Matrimony" />
      </div>
      <nav className="sidebar__nav">
        {NAV_ITEMS.filter((item) => hasAnyRole(roles, item.roles)).map(
          (item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={onNavigate}
              className={({ isActive }) =>
                `sidebar__link ${isActive ? "sidebar__link--active" : ""}`
              }
              end={item.to === "/"}
            >
              {item.label}
            </NavLink>
          ),
        )}
      </nav>
    </aside>
  );
}
