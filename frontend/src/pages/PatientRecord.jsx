import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeftIcon, FolderOpenIcon } from "@heroicons/react/24/outline";
import { ErrorMessage, Loading } from "../components/UI/Feedback";
import PatientForm from "../components/Patient/PatientForm";
import { AssessmentPanel, DiabetesPredictionPanel, FamilyPanel, MeasurementsPanel, VariantPanel } from "../components/Patient/RecordPanels";
import { useAction } from "../utils/actions";
import { request } from "../utils/api";

const sections = [
  ["profile", "Profile"], ["measurements", "Measurements"], ["diabetes", "Diabetes prediction"], ["variants", "Variants"],
  ["family", "Family history"], ["analysis", "Genetic review"],
];

export function NewPatient() {
  const navigate = useNavigate();
  return (
    <>
      <Link className="text-link back-link" to="/patients"><ArrowLeftIcon aria-hidden="true" /> Patients</Link>
      <header className="page-heading"><div><h1>Add patient</h1><p>Create a profile for measurements, lab results, and genetic reviews.</p></div></header>
      <div className="surface form-surface">
        <PatientForm onSave={async (body) => {
          const { patient } = await request("/patients", { method: "POST", body });
          navigate("/patients/" + patient.id);
        }} onCancel={() => navigate("/patients")} />
      </div>
    </>
  );
}

function ProfileDetails({ patient }) {
  return (
    <dl className="detail-grid">
      <div><dt>Age</dt><dd>{patient.age}</dd></div>
      <div><dt>Gender</dt><dd>{patient.gender}</dd></div>
      <div className="detail-wide"><dt>Conditions or clinical notes</dt><dd>{patient.condition || "None recorded"}</dd></div>
    </dl>
  );
}

function SharingControls({ patient, onChange }) {
  const action = useAction();
  const [copied, setCopied] = useState(false);
  const path = "/patients/" + patient.id + "/review-id";

  function updateSharing(method) {
    action.run(async () => {
      const { review_id } = await request(path, { method });
      setCopied(false);
      onChange((record) => ({ ...record, review_id }));
    });
  }

  return (
    <>
      <h2>Share patient record</h2>
      <p className="muted">A signed-in doctor can use the review ID to view this record. Share it directly with the doctor you want to consult.</p>
      {patient.review_id ? (
        <div className="form-stack">
          <label>Patient review ID
            <input value={patient.review_id} readOnly onFocus={(event) => event.target.select()} />
          </label>
          <div className="actions">
            {navigator.clipboard && <button className="button secondary compact" disabled={action.busy}
              onClick={() => action.run(async () => {
                await navigator.clipboard.writeText(patient.review_id);
                setCopied(true);
              })}>{copied ? "ID copied" : "Copy ID"}</button>}
            <button className="button secondary compact" disabled={action.busy} onClick={() => updateSharing("DELETE")}>Stop sharing</button>
          </div>
        </div>
      ) : (
        <div><button className="button secondary" disabled={action.busy} onClick={() => updateSharing("POST")}>
          {action.busy ? "Creating ID…" : "Create patient review ID"}
        </button></div>
      )}
      <ErrorMessage message={action.error} />
    </>
  );
}

function ProfilePanel({ patient, onChange }) {
  const [editing, setEditing] = useState(false);
  const [creatingLogin, setCreatingLogin] = useState(false);
  const [archiving, setArchiving] = useState(false);
  const navigate = useNavigate();
  const action = useAction();
  const loginAction = useAction();
  const base = "/patients/" + patient.id;

  function createPatientLogin(event) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    loginAction.run(async () => {
      const { username } = await request("/auth/patient-accounts/" + patient.id, { method: "POST", body });
      onChange((record) => ({ ...record, has_account: true, patient_username: username }));
      setCreatingLogin(false);
    });
  }

  return (
    <div className="two-columns">
      <section className="surface">
        <header className="section-head"><h2>Patient profile</h2>
          {!editing && <button className="button secondary compact" onClick={() => setEditing(true)}>Edit profile</button>}
        </header>
        {editing ? <PatientForm patient={patient} onSave={async (body) => {
          const data = await request(base, { method: "PUT", body });
          onChange(() => data.patient);
          setEditing(false);
        }} onCancel={() => setEditing(false)} /> : <ProfileDetails patient={patient} />}
      </section>
      <section className="surface">
        <h2>Patient login</h2>
        {patient.has_account ? (
          <p className="muted" role="status">
            {patient.patient_username ? <>The patient can sign in as <strong>{patient.patient_username}</strong>.</>
              : "A patient login is linked to this record."}
          </p>
        ) : creatingLogin ? (
          <form className="form-stack" onSubmit={createPatientLogin}>
            <p className="muted">Have the patient choose a password of at least 12 characters. They can then select Patient on the sign-in page.</p>
            <label>Patient username<input name="username" minLength={3} maxLength={80} autoComplete="section-new-patient username" required /></label>
            <label>Patient email<input name="email" type="email" maxLength={120} autoComplete="section-new-patient email" required /></label>
            <label>Patient password<input name="password" type="password" minLength={12} maxLength={72}
              autoComplete="section-new-patient new-password" required /></label>
            <ErrorMessage message={loginAction.error} />
            <div className="actions">
              <button className="button primary" disabled={loginAction.busy}>{loginAction.busy ? "Creating…" : "Create patient login"}</button>
              <button className="button secondary" type="button" disabled={loginAction.busy} onClick={() => setCreatingLogin(false)}>Cancel</button>
            </div>
          </form>
        ) : (
          <>
            <p className="muted">Set up a login so the patient can view this record.</p>
            <div><button className="button secondary" onClick={() => setCreatingLogin(true)}>Set up patient login</button></div>
          </>
        )}
        <div className="section-divider" />
        <SharingControls patient={patient} onChange={onChange} />
        <div className="section-divider" />
        {archiving ? (
          <>
            <p className="muted">Archive this record? It can be restored from Patients.</p>
            <div className="actions">
              <button className="button danger" disabled={action.busy} onClick={() => action.run(async () => {
                await request(base, { method: "DELETE" });
                navigate("/patients");
              })}>Confirm archive</button>
              <button className="button secondary" disabled={action.busy} onClick={() => setArchiving(false)}>Cancel</button>
            </div>
          </>
        ) : <button className="button danger-quiet" onClick={() => setArchiving(true)}>Archive record</button>}
        <ErrorMessage message={action.error} />
      </section>
    </div>
  );
}

export function RecordView({ patient, onChange, readOnly = false, sharedReview = false }) {
  const [params, setParams] = useSearchParams();
  const tab = sections.find(([key]) => key === params.get("tab"))?.[0] || "profile";

  return (
    <>
      {!readOnly && <Link className="text-link back-link" to="/patients"><ArrowLeftIcon aria-hidden="true" /> Patients</Link>}
      <header className="patient-heading">
        <div className="profile-icon"><FolderOpenIcon aria-hidden="true" /></div>
        <div>
          <h1>{patient.name}</h1>
          <p>Patient record #{patient.id} · Age {patient.age}{sharedReview && " · Read-only review"}</p>
        </div>
      </header>
      <nav className="record-tabs" aria-label="Patient record sections">
        {sections.map(([key, name]) => (
          <button key={key} onClick={() => setParams({ tab: key }, { replace: true })}
            aria-current={tab === key ? "page" : undefined}>{name}</button>
        ))}
      </nav>
      {tab === "profile" && (readOnly
        ? <section className="surface"><h2>{sharedReview ? "Patient profile" : "My profile"}</h2><ProfileDetails patient={patient} /></section>
        : <ProfilePanel patient={patient} onChange={onChange} />)}
      {tab === "measurements" && <MeasurementsPanel patient={patient} onChange={onChange} readOnly={readOnly}
        onPredict={(id) => setParams({ tab: "diabetes", measurement: String(id) }, { replace: true })} />}
      {tab === "diabetes" && <DiabetesPredictionPanel key={params.get("measurement")} patient={patient} onChange={onChange}
        readOnly={readOnly} initialMeasurementId={params.get("measurement")}
        onAddMeasurements={() => setParams({ tab: "measurements" }, { replace: true })} />}
      {tab === "variants" && <VariantPanel patient={patient} onChange={onChange} readOnly={readOnly} />}
      {tab === "family" && <FamilyPanel patient={patient} onChange={onChange} readOnly={readOnly} />}
      {tab === "analysis" && <AssessmentPanel patient={patient} onChange={onChange} readOnly={readOnly}
        onAddVariant={() => setParams({ tab: "variants" }, { replace: true })} />}
    </>
  );
}

function RecordLoader({ path, readOnly }) {
  const [state, setState] = useState({ data: null, error: "" });

  useEffect(() => {
    const controller = new AbortController();
    request(path, { signal: controller.signal }).then(({ patient }) => {
      if (!controller.signal.aborted) setState({ data: patient, error: "" });
    }).catch((error) => {
      if (error.name !== "AbortError") setState({ data: null, error: error.message });
    });
    return () => controller.abort();
  }, [path]);

  if (state.error) return <div className="surface"><ErrorMessage message={state.error} /></div>;
  if (!state.data) return <Loading label="Opening patient record…" />;
  return <RecordView patient={state.data} readOnly={readOnly} onChange={(update) =>
    setState((current) => ({ ...current, data: update(current.data) }))} />;
}

export function OwnRecord() {
  return <RecordLoader path="/patients/me" readOnly />;
}

export function SharedPatientReview() {
  const [patient, setPatient] = useState(null);
  const [, setParams] = useSearchParams();
  const action = useAction();

  function openRecord(event) {
    event.preventDefault();
    const reviewId = new FormData(event.currentTarget).get("review_id");
    action.run(async () => {
      const data = await request("/patients/review", { method: "POST", body: { review_id: reviewId } });
      setParams({}, { replace: true });
      setPatient(data.patient);
    });
  }

  return (
    <>
      <div className="actions">
        <Link className="text-link" to="/patients"><ArrowLeftIcon aria-hidden="true" /> Patients</Link>
        {patient && <button className="button secondary compact" onClick={() => setPatient(null)}>Review another patient</button>}
      </div>
      {patient ? <RecordView patient={patient} readOnly sharedReview /> : (
        <section className="surface form-surface">
          <h1>Review by patient ID</h1>
          <p className="muted">Enter the patient review ID (starting with ML-) shared by the doctor who manages the record.</p>
          <form className="form-stack" onSubmit={openRecord}>
            <label>Patient review ID<input name="review_id" maxLength={35} autoComplete="off" spellCheck={false} required /></label>
            <ErrorMessage message={action.error} />
            <div><button className="button primary" disabled={action.busy}>{action.busy ? "Opening record…" : "Open patient record"}</button></div>
          </form>
        </section>
      )}
    </>
  );
}

export default function PatientRecord() {
  const { id } = useParams();
  return <RecordLoader key={id} path={"/patients/" + encodeURIComponent(id)} />;
}
