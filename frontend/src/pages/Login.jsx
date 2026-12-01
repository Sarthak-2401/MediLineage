import { useState } from "react";
import { ArrowRightIcon, ClipboardDocumentListIcon, FingerPrintIcon, ShieldCheckIcon } from "@heroicons/react/24/outline";
import { ErrorMessage } from "../components/UI/Feedback";
import { request } from "../utils/api";

export default function Login({ onLogin }) {
  const [activating, setActivating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    setError("");
    setBusy(true);
    try {
      const { user } = await request(activating ? "/auth/activate" : "/auth/login", { method: "POST", body });
      onLogin(user);
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  }

  function changeMode(mode) {
    setActivating(mode);
    setError("");
  }

  return (
    <main className="login-page">
      <section className="login-intro" aria-label="About MediLineage">
        <div className="brand"><img src="/medilineage.svg" width="44" height="44" alt="" />MediLineage</div>
        <div className="login-intro-copy">
          <h1>Patient records and genetic insights in one place.</h1>
          <ul>
            <li><ClipboardDocumentListIcon aria-hidden="true" /> Manage patient records and measurements</li>
            <li><FingerPrintIcon aria-hidden="true" /> Review variants with linked ClinVar evidence</li>
            <li><ShieldCheckIcon aria-hidden="true" /> Give patients private access to their records</li>
          </ul>
        </div>
      </section>
      <section className="login-content" aria-labelledby="auth-title">
        <div className="login-card">
          <div className="login-switch">
            <button onClick={() => changeMode(false)} type="button" aria-pressed={!activating} disabled={busy}>Sign in</button>
            <button onClick={() => changeMode(true)} type="button" aria-pressed={activating} disabled={busy}>Activate account</button>
          </div>
          <h2 id="auth-title">{activating ? "Activate your account" : "Sign in to MediLineage"}</h2>
          <p className="muted">{activating ? "Enter the invitation code from your doctor." : "Use your doctor or patient account."}</p>
          <form onSubmit={submit} key={String(activating)} className="form-stack">
            {activating && <label>Invitation code<input name="code" maxLength={100} autoComplete="off" required /></label>}
            <label>Username<input name="username" maxLength={80} autoComplete="username" required /></label>
            {activating && <label>Email<input name="email" type="email" maxLength={120} autoComplete="email" required /></label>}
            <label>Password
              <input name="password" type="password" minLength={activating ? 12 : undefined} maxLength={72}
                autoComplete={activating ? "new-password" : "current-password"} required />
            </label>
            <ErrorMessage message={error} />
            <button className="button primary login-submit" disabled={busy}>
              {busy ? "Please wait…" : activating ? "Activate account" : "Sign in"}<ArrowRightIcon aria-hidden="true" />
            </button>
          </form>
        </div>
      </section>
    </main>
  );
}
