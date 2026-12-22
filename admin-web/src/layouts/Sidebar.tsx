import { NavLink } from "react-router-dom";
import logo from "../assets/logo.png";
import "./Sidebar.css";

const NAV_ITEMS = [
  { label: "Dashboard", to: "/" },
  { label: "Profiles", to: "/profiles" },
  { label: "Verification", to: "/verification" },
  { label: "Subscriptions", to: "/subscriptions" },
  { label: "Settings", to: "/settings" },
];

interface SidebarProps {
  isOpen: boolean;
  onNavigate: () => void;
}

export function Sidebar({ isOpen, onNavigate }: SidebarProps) {
  return (
    <aside className={`sidebar ${isOpen ? "sidebar--open" : ""}`}>
      <div className="sidebar__brand">
        <img src={logo} alt="Nissi Matrimony" />
      </div>
      <nav className="sidebar__nav">
        {NAV_ITEMS.map((item) => (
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
        ))}
      </nav>
    </aside>
  );
}
