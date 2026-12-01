import { NavLink } from "react-router-dom";
import {
  ChartBarSquareIcon, ClipboardDocumentListIcon, HomeIcon, TagIcon, UserGroupIcon,
} from "@heroicons/react/24/outline";

const doctorLinks = [
  { to: "/", label: "Overview", icon: HomeIcon },
  { to: "/patients", label: "Patients", icon: ClipboardDocumentListIcon },
  { to: "/variants", label: "Genetic variants", icon: TagIcon },
  { to: "/family", label: "Family history", icon: UserGroupIcon },
  { to: "/analytics", label: "Analytics", icon: ChartBarSquareIcon },
];

export default function Sidebar({ user, menuOpen, onNavigate }) {
  const links = user.role === "doctor" ? doctorLinks : [{ to: "/", label: "My health record", icon: HomeIcon }];
  return (
    <aside id="sidebar" className={menuOpen ? "sidebar sidebar-open" : "sidebar"}>
      <NavLink to="/" className="brand" onClick={onNavigate}>
        <img src="/medilineage.svg" width="40" height="40" alt="" />
        <span>MediLineage</span>
      </NavLink>
      <nav aria-label="Main navigation">
        {links.map(({ to, label, icon }) => {
          const Icon = icon;
          return <NavLink className="nav-item" key={to} to={to} end={to === "/"} onClick={onNavigate}>
            <Icon aria-hidden="true" />{label}
          </NavLink>;
        })}
      </nav>
    </aside>
  );
}
