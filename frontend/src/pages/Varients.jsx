import { PatientDirectory } from "./Patients";

export default function Variants() {
  return (
    <>
      <header className="page-heading"><div><h1>Genetic variants</h1>
        <p>Select a patient to record lab findings and review ClinVar evidence.</p></div></header>
      <PatientDirectory tab="variants" />
    </>
  );
}
