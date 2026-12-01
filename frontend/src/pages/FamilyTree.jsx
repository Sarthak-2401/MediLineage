import { PatientDirectory } from "./Patients";

export default function FamilyTree() {
  return (
    <>
      <header className="page-heading"><div><h1>Family history</h1>
        <p>Select a patient to record health conditions reported in their family.</p></div></header>
      <PatientDirectory tab="family" />
    </>
  );
}
