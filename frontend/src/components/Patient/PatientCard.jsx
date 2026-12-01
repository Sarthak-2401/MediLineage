import { Link } from "react-router-dom";
import { ArrowUpRightIcon } from "@heroicons/react/24/outline";
import { AssessmentBadge } from "./RecordPanels";

export default function PatientCard({ patient, tab }) {
  return (
    <Link className="record-item" to={"/patients/" + patient.id + (tab ? "?tab=" + tab : "")}>
      <span className="record-avatar" aria-hidden="true">{patient.name.slice(0, 2).toUpperCase()}</span>
      <span className="record-label">
        <strong>{patient.name}</strong>
        <small>Record #{patient.id} · Age {patient.age}</small>
      </span>
      <span className="record-summary"><AssessmentBadge status={patient.assessment_status} /></span>
      <ArrowUpRightIcon className="record-arrow" aria-hidden="true" />
    </Link>
  );
}
