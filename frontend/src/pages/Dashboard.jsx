import { Link } from "react-router-dom";
import { ArrowRightIcon, ClipboardDocumentListIcon, FingerPrintIcon, PlusIcon, UsersIcon } from "@heroicons/react/24/outline";
import { EmptyState, ErrorMessage, Loading } from "../components/UI/Feedback";
import PatientCard from "../components/Patient/PatientCard";
import { usePatientList } from "../store/hooks";
import bg from "../assets/bg.jpg";

export default function Dashboard() {
  const { items, loading, error } = usePatientList();
  const patients = items.filter((patient) => !patient.archived);
  const reviewed = patients.filter((patient) => patient.assessment_status);
  const findings = reviewed.filter((patient) => patient.assessment_status === "finding");
  const stats = [
    { label: "Active patients", value: patients.length, icon: UsersIcon, tone: "blue" },
    { label: "Reviewed patients", value: reviewed.length, icon: FingerPrintIcon, tone: "green" },
    { label: "Patients with findings", value: findings.length, icon: ClipboardDocumentListIcon, tone: "indigo" },
  ];

  return (
    <>
      <section className="overview-hero" style={{ "--overview-image": "url(" + bg + ")" }}>
        <div>
          <h1>Patient overview</h1>
          <p>Manage patient records, track measurements, and review genetic findings.</p>
          <Link className="button hero-button" to="/patients/new"><PlusIcon aria-hidden="true" /> Add patient</Link>
        </div>
      </section>
      <div className="stats-grid">
        {stats.map(({ label, value, icon, tone }) => {
          const Icon = icon;
          return <div className="stat-card" key={label}>
            <div className={"stat-icon " + tone}><Icon aria-hidden="true" /></div>
            <div><span>{label}</span><strong>{loading || error ? "—" : value}</strong></div>
          </div>;
        })}
      </div>
      <section className="surface">
        <header className="section-head">
          <h2>Patient records</h2>
          <Link className="text-link" to="/patients">View all <ArrowRightIcon aria-hidden="true" /></Link>
        </header>
        {loading && <Loading label="Loading patient records…" />}
        <ErrorMessage message={error} />
        {!loading && !error && (patients.length
          ? <div className="record-list">{patients.slice(0, 5).map((patient) => <PatientCard key={patient.id} patient={patient} />)}</div>
          : <EmptyState icon={ClipboardDocumentListIcon} title="No patient records yet" description="Create a record to save measurements and review variants." />)}
      </section>
    </>
  );
}
