import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import Navbar from "../Navigation/Navbar";
import Sidebar from "../Navigation/Sidebar";

export default function Layout({ user, onLogout }) {
  const { pathname } = useLocation();
  const [menuPath, setMenuPath] = useState(null);
  const menuOpen = menuPath === pathname;
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <Sidebar user={user} menuOpen={menuOpen} onNavigate={() => setMenuPath(null)} />
      <div className="app-workspace">
        <Navbar user={user} onLogout={onLogout} menuOpen={menuOpen}
          onToggle={() => setMenuPath(menuOpen ? null : pathname)} />
        <main id="main-content" className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
