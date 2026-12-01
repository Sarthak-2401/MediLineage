import { useState } from "react";
import { ArrowRightIcon, ClipboardDocumentListIcon, FingerPrintIcon, ShieldCheckIcon } from "@heroicons/react/24/outline";
import { ErrorMessage } from "../components/UI/Feedback";
import { request } from "../utils/api";

export default function Login({ onLogin }) {
  const [role, setRole] = useState("patient");
  const [registering, setRegistering] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const isPatient = role === "patient";
  const accountType = isPatient ? "Patient" : "Doctor";

  async function submit(event) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    setError("");
    setBusy(true);
    try {
      const path = registering ? "/auth/register-doctor" : "/auth/login";
      const { user } = await request(path, { method: "POST", body: { ...body, role } });
      onLogin(user);
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  }

  function selectRole(nextRole) {
    setRole(nextRole);
    setRegistering(false);
    setError("");
  }

  function showRegistration(value) {
    setRegistering(value);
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
          <div className="login-switch" data-role={role} role="group" aria-label="Account type">
            <button onClick={() => selectRole("patient")} type="button" aria-pressed={isPatient} disabled={busy}>Patient</button>
            <button onClick={() => selectRole("doctor")} type="button" aria-pressed={!isPatient} disabled={busy}>Doctor</button>
          </div>
          <h2 id="auth-title">{registering ? "Create a doctor account" : accountType + " sign in"}</h2>
          <p className="muted" id="login-instructions">{registering
            ? "Register to add patients and review records shared with you."
            : isPatient
            ? "Sign in with the account your doctor set up for you to view your own health record."
            : "Use your doctor account to manage the patient records assigned to you."}</p>
          <form onSubmit={submit} key={registering ? "registration" : role} className="form-stack" aria-describedby="login-instructions">
            <label>Username<input name="username" minLength={registering ? 3 : undefined} maxLength={80}
              autoComplete={"section-" + role + " username"} required /></label>
            {registering && <label>Email<input name="email" type="email" maxLength={120} autoComplete="email" required /></label>}
            <label>Password
              <input name="password" type="password" minLength={registering ? 12 : undefined} maxLength={72}
                autoComplete={registering ? "new-password" : "section-" + role + " current-password"} required />
              {registering && <small>Use at least 12 characters.</small>}
            </label>
            <ErrorMessage message={error} />
            <button className="button primary login-submit" disabled={busy}>
              {registering ? (busy ? "Creating account…" : "Create doctor account")
                : (busy ? "Signing in…" : "Sign in as " + accountType)}<ArrowRightIcon aria-hidden="true" />
            </button>
          </form>
          {!isPatient && <button className="text-link" type="button" disabled={busy} onClick={() => showRegistration(!registering)}>
            {registering ? "Back to doctor sign in" : "Register as a doctor"}
          </button>}
        </div>
      </section>
    </main>
  );
}
