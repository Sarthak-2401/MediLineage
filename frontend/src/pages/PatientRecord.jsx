import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeftIcon, FolderOpenIcon } from "@heroicons/react/24/outline";
import { ErrorMessage, Loading } from "../components/UI/Feedback";
import PatientForm from "../components/Patient/PatientForm";
import { AssessmentPanel, FamilyPanel, MeasurementsPanel, VariantPanel } from "../components/Patient/RecordPanels";
import { useAction } from "../utils/actions";
import { request } from "../utils/api";

const sections = [
  ["profile", "Profile"], ["measurements", "Measurements"], ["variants", "Variants"],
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

function ProfilePanel({ patient, onChange }) {
  const [editing, setEditing] = useState(false);
  const [invite, setInvite] = useState("");
  const [archiving, setArchiving] = useState(false);
  const navigate = useNavigate();
  const action = useAction();
  const base = "/patients/" + patient.id;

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
        }} onCancel={() => setEditing(false)} /> : (
          <dl className="detail-grid">
            <div><dt>Age</dt><dd>{patient.age}</dd></div>
            <div><dt>Gender</dt><dd>{patient.gender}</dd></div>
            <div className="detail-wide"><dt>Conditions or clinical notes</dt><dd>{patient.condition || "None recorded"}</dd></div>
          </dl>
        )}
      </section>
      <section className="surface">
        <h2>Patient portal</h2>
        <p className="muted">{patient.has_account ? "A patient account is linked to this record."
          : "Generate a one-time invitation so this patient can view their own record."}</p>
        {!patient.has_account && <button className="button secondary" disabled={action.busy} onClick={() => action.run(async () => {
          const { code } = await request("/auth/invite/" + patient.id, { method: "POST" });
          setInvite(code);
        })}>{invite ? "Generate new invitation" : "Generate invitation"}</button>}
        {invite && <label className="invite-code">Invitation code <input aria-label="Invitation code" value={invite} readOnly onFocus={(event) => event.target.select()} />
          <small>Expires after 24 hours. Share it directly with the patient.</small></label>}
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

export function RecordView({ patient, onChange, readOnly = false }) {
  const [params, setParams] = useSearchParams();
  const available = readOnly ? sections.filter(([key]) => key !== "profile") : sections;
  const tab = available.find(([key]) => key === params.get("tab"))?.[0] || (readOnly ? "analysis" : "profile");

  return (
    <>
      {!readOnly && <Link className="text-link back-link" to="/patients"><ArrowLeftIcon aria-hidden="true" /> Patients</Link>}
      <header className="patient-heading">
        <div className="profile-icon"><FolderOpenIcon aria-hidden="true" /></div>
        <div><h1>{patient.name}</h1><p>Patient record #{patient.id} · Age {patient.age}</p></div>
      </header>
      <nav className="record-tabs" aria-label="Patient record sections">
        {available.map(([key, name]) => (
          <button key={key} onClick={() => setParams({ tab: key }, { replace: true })}
            aria-current={tab === key ? "page" : undefined}>{name}</button>
        ))}
      </nav>
      {tab === "profile" && <ProfilePanel patient={patient} onChange={onChange} />}
      {tab === "measurements" && <MeasurementsPanel patient={patient} onChange={onChange} readOnly={readOnly} />}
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

export default function PatientRecord() {
  const { id } = useParams();
  return <RecordLoader key={id} path={"/patients/" + encodeURIComponent(id)} />;
}
