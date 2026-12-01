import ChartCard from "../components/UI/ChartCard";
import { ErrorMessage, Loading } from "../components/UI/Feedback";
import PatientCard from "../components/Patient/PatientCard";
import { usePatientList } from "../store/hooks";
import { geneticReviewLabel } from "../utils/geneticReview";

const categories = [
  { id: "finding", tone: "indigo" },
  { id: "uncertain", tone: "blue" },
  { id: "benign", tone: "green" },
  { id: null, tone: "slate" },
];

export default function Analytics() {
  const { items, error, loading } = usePatientList();
  const patients = items.filter((patient) => !patient.archived);
  return (
    <>
      <header className="page-heading"><div><h1>Analytics</h1>
        <p>Latest saved genetic review for each active patient.</p></div></header>
      {loading && <Loading />}
      <ErrorMessage message={error} />
      {!loading && !error && <>
        <ChartCard title="Genetic assessment overview">
          <div className="bars">
            {categories.map(({ id, tone }) => {
              const name = geneticReviewLabel(id);
              const count = patients.filter((patient) => patient.assessment_status === id).length;
              const share = patients.length ? 100 * count / patients.length : 0;
              return <div className="bar-row" key={name}>
                <span>{name}</span><strong>{count}</strong>
                <div className="bar-track"><div className={"bar-fill " + tone} style={{ width: share + "%" }} /></div>
              </div>;
            })}
          </div>
        </ChartCard>
        <ChartCard title="Patient reports">
          {patients.length ? <div className="record-list">{patients.map((patient) => <PatientCard patient={patient} tab="analysis" key={patient.id} />)}</div>
            : <p className="muted">Patient reports appear here after records are created.</p>}
        </ChartCard>
      </>}
    </>
  );
}
