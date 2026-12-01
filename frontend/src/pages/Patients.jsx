import { useState } from "react";
import { Link } from "react-router-dom";
import { ClipboardDocumentListIcon, MagnifyingGlassIcon, PlusIcon } from "@heroicons/react/24/outline";
import PatientCard from "../components/Patient/PatientCard";
import { EmptyState, ErrorMessage, Loading } from "../components/UI/Feedback";
import { usePatientList } from "../store/hooks";
import { useAction } from "../utils/actions";
import { request } from "../utils/api";

export function PatientDirectory({ tab, includeArchived = false }) {
  const [query, setQuery] = useState("");
  const { items, loading, error, refresh } = usePatientList(includeArchived);
  const action = useAction();
  const filter = query.trim().toLowerCase();
  const matches = items.filter((patient) => (includeArchived || !patient.archived) &&
    (!filter || patient.name.toLowerCase().includes(filter) || String(patient.id) === filter));

  return (
    <section className="surface directory">
      <label className="search-field">
        <MagnifyingGlassIcon aria-hidden="true" />
        <input type="search" placeholder="Search by name or record ID" value={query}
          aria-label="Search by name or record ID" onChange={(event) => setQuery(event.target.value)} />
      </label>
      {loading && <Loading label="Loading patient records…" />}
      <ErrorMessage message={error || action.error} />
      {error && <button className="button secondary" onClick={() => action.run(refresh)}>Retry</button>}
      {!loading && !error && (matches.length ? (
        <div className="record-list">
          {matches.map((patient) => patient.archived ? (
            <div className="record-item archived-row" key={patient.id}>
              <span className="record-label"><strong>{patient.name}</strong><small>Record #{patient.id} · Archived</small></span>
              <button className="button secondary" disabled={action.busy} onClick={() => action.run(async () => {
                await request("/patients/" + patient.id + "/restore", { method: "POST" });
                await refresh();
              })}>Restore</button>
            </div>
          ) : <PatientCard patient={patient} tab={tab} key={patient.id} />)}
        </div>
      ) : (
        <EmptyState icon={ClipboardDocumentListIcon}
          title={filter ? "No matching records" : "No patient records yet"}
          description={filter ? "Try searching for a different name or ID." : "Add a patient to create a record."} />
      ))}
    </section>
  );
}

export default function Patients() {
  const [includeArchived, setIncludeArchived] = useState(false);
  return (
    <>
      <header className="page-heading">
        <div><h1>Patients</h1><p>Find and manage the records assigned to you.</p></div>
        <div className="actions">
          <Link to="/patients/review" className="button secondary">Review by patient ID</Link>
          <Link to="/patients/new" className="button primary"><PlusIcon aria-hidden="true" /> Add patient</Link>
        </div>
      </header>
      <div className="directory-options">
        <label className="checkbox-label"><input type="checkbox" checked={includeArchived}
          onChange={(event) => setIncludeArchived(event.target.checked)} /> Include archived records</label>
      </div>
      <PatientDirectory includeArchived={includeArchived} />
    </>
  );
}
