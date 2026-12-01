import { useState } from "react";
import { ArrowRightStartOnRectangleIcon, Bars3Icon, XMarkIcon } from "@heroicons/react/24/outline";
import { ErrorMessage } from "../UI/Feedback";

export default function Navbar({ user, onLogout, menuOpen, onToggle }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function leave() {
    setBusy(true);
    setError("");
    try {
      await onLogout();
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  }

  return (
    <header className="topbar">
      <div className="topbar-row">
        <div className="topbar-title">
          <button className="button icon-button mobile-control" aria-label={menuOpen ? "Close menu" : "Open menu"}
            aria-expanded={menuOpen} aria-controls="sidebar" onClick={onToggle}>
            {menuOpen ? <XMarkIcon /> : <Bars3Icon />}
          </button>
          <span className="mobile-brand">MediLineage</span>
          <span className="desktop-workspace">{user.role === "doctor" ? "Doctor workspace" : "Patient portal"}</span>
        </div>
        <div className="topbar-account">
          <span className="avatar">{user.username.slice(0, 1).toUpperCase()}</span>
          <span className="account-name">{user.username}</span>
          <button className="button signout" onClick={leave} disabled={busy}>
            <ArrowRightStartOnRectangleIcon aria-hidden="true" />
            <span>{busy ? "Signing out…" : "Sign out"}</span>
          </button>
        </div>
      </div>
      <ErrorMessage message={error} />
    </header>
  );
}
