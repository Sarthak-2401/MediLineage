import { useState } from "react";
import { ArrowTopRightOnSquareIcon, ClipboardDocumentListIcon, FingerPrintIcon, PlusIcon, UserGroupIcon } from "@heroicons/react/24/outline";
import { EmptyState, ErrorMessage } from "../UI/Feedback";
import { useAction } from "../../utils/actions";
import { request } from "../../utils/api";
import { geneticReviewLabel } from "../../utils/geneticReview";

const reviewSummaries = {
  finding: "At least one of the DNA changes checked may contribute to a health condition.",
  uncertain: "There isn’t enough clear information to tell what at least one of the checked DNA changes means for health.",
  benign: "All the DNA changes checked in this review are considered harmless or likely harmless.",
};

const changeSummaries = {
  finding: "This change may contribute to a health condition.",
  uncertain: "There isn’t enough clear information to say what this change means for health.",
  benign: "This change is considered harmless or likely harmless.",
};
const measurements = [
  ["glucose", "Glucose", "mg/dL", 1000],
  ["blood_pressure", "Diastolic blood pressure", "mmHg", 250],
  ["insulin", "Insulin", "µU/mL", 2000],
  ["bmi", "BMI", "kg/m²", 150],
  ["skin_thickness", "Skin thickness", "mm", 150],
];
const relationships = [
  "Mother", "Father", "Sibling", "Child", "Maternal grandparent", "Paternal grandparent", "Aunt or uncle", "Other relative",
];
const zygosityOptions = ["Heterozygous", "Homozygous", "Hemizygous", "Not reported"];

function displayDate(value) {
  const date = new Date(value.length === 10 ? value + "T12:00:00" : value);
  return new Intl.DateTimeFormat(undefined, { year: "numeric", month: "short", day: "numeric" }).format(date);
}

const reviewTimeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function AssessmentBadge({ status }) {
  return <span className={"status-badge " + (status || "pending")}>{geneticReviewLabel(status)}</span>;
}

function supportsDiabetesPrediction(row) {
  return measurements.every(([key]) => Number.isFinite(row.values[key]));
}

function MeasurementValues({ values }) {
  return (
    <dl className="measurements-list">
      {measurements.map(([key, label, unit]) => <div key={key}><dt>{label}</dt>
        <dd>{values[key] != null ? values[key] + " " + unit : "Not recorded"}</dd></div>)}
    </dl>
  );
}

export function MeasurementsPanel({ patient, onChange, readOnly, onPredict }) {
  const action = useAction();

  function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const body = { measured_on: values.get("measured_on") };
    for (const [key] of measurements) {
      const value = values.get(key);
      if (value !== "") body[key] = Number(value);
    }
    action.run(async () => {
      const { measurement } = await request("/patients/" + patient.id + "/measurements", { method: "POST", body });
      onChange((record) => ({ ...record, measurements: [measurement, ...record.measurements].sort((a, b) =>
        b.measured_on.localeCompare(a.measured_on) || b.id - a.id) }));
      form.reset();
    });
  }

  return (
    <div className="panel-stack">
      {!readOnly && (
        <section className="surface">
          <h2>Add measurements</h2>
          <form onSubmit={submit} className="form-stack">
            <div className="form-grid measurements-grid">
              <label>Date measured<input name="measured_on" type="date" required /></label>
              {measurements.map(([key, label, unit, max]) => (
                <label key={key}>{label} ({unit})<input name={key} type="number" min={0} max={max} step="any" /></label>
              ))}
            </div>
            <ErrorMessage message={action.error} />
            <div><button className="button primary" disabled={action.busy}><PlusIcon aria-hidden="true" /> Save measurements</button></div>
          </form>
        </section>
      )}
      <section className="surface">
        <h2>Measurement history</h2>
        {patient.measurements.length ? (
          <div className="panel-stack">
            {patient.measurements.map((row) => (
              <article className="inner-card" key={row.id}>
                <header className="section-head">
                  <h3>{displayDate(row.measured_on)}</h3>
                  {!readOnly && supportsDiabetesPrediction(row) && (
                    <button className="button secondary compact" onClick={() => onPredict(row.id)}>
                      Use for diabetes prediction
                    </button>
                  )}
                </header>
                <MeasurementValues values={row.values} />
              </article>
            ))}
          </div>
        ) : <EmptyState icon={ClipboardDocumentListIcon} title="No measurements recorded" />}
      </section>
    </div>
  );
}

export function DiabetesPredictionPanel({ patient, onChange, readOnly, initialMeasurementId, onAddMeasurements }) {
  const action = useAction();
  const complete = patient.measurements.filter(supportsDiabetesPrediction);
  const [measurementId, setMeasurementId] = useState(Number(initialMeasurementId));
  const selected = complete.find((row) => row.id === measurementId) || complete[0];

  function submit(event) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const body = { patient_id: patient.id, measurement_id: selected.id, age: Number(values.get("age")) };
    action.run(async () => {
      const { prediction } = await request("/analysis/diabetes", { method: "POST", body });
      onChange((record) => ({ ...record, diabetes_predictions: [prediction, ...record.diabetes_predictions] }));
    });
  }

  return (
    <div className="panel-stack">
      {!readOnly && <section className="surface">
        <div>
          <h2>Diabetes prediction</h2>
          <p className="muted">Run the original diabetes model using five readings from one measurement set and the patient's age on that date.</p>
        </div>
        {selected ? (
          <form className="form-stack" onSubmit={submit}>
            <div className="form-grid">
              <label>Measurement set
                <select value={selected.id} disabled={action.busy} onChange={(event) => setMeasurementId(Number(event.target.value))}>
                  {complete.map((row) => <option key={row.id} value={row.id}>{displayDate(row.measured_on)} · Set #{row.id}</option>)}
                </select>
              </label>
              <label>Age at measurement
                <input name="age" type="number" min={0} max={130} required defaultValue={patient.age} disabled={action.busy} />
              </label>
            </div>
            <div className="inner-card"><MeasurementValues values={selected.values} /></div>
            <ErrorMessage message={action.error} />
            <div><button className="button primary" disabled={action.busy}>
              {action.busy ? "Running prediction…" : "Run and save prediction"}
            </button></div>
          </form>
        ) : (
          <EmptyState icon={ClipboardDocumentListIcon} title="A complete measurement set is needed"
            description="Save glucose, diastolic blood pressure, skin thickness, insulin, and BMI together.">
            <button className="button secondary" onClick={onAddMeasurements}>Add measurements</button>
          </EmptyState>
        )}
      </section>}
      <section className="surface">
        <h2>Diabetes prediction history</h2>
        {patient.diabetes_predictions.length ? (
          <>
            <p className="clinical-note">The percentage is the model’s score. Clinical tests are needed to confirm whether the patient has diabetes.</p>
            <div className="panel-stack">
              {patient.diabetes_predictions.map((prediction) => (
                <details className="assessment" key={prediction.id}>
                  <summary>
                    <span>
                      <strong>{prediction.outcome === 1 ? "Model suggests diabetes" : "Model suggests no diabetes"}</strong>
                      <small>Saved {displayDate(prediction.created_at)}</small>
                    </span>
                    <span className={"status-badge prediction-score " + (prediction.outcome === 1 ? "finding" : "pending")}>
                      <strong>{prediction.probability.toFixed(2)}%</strong>
                      <small>Diabetes model score</small>
                    </span>
                  </summary>
                  <div className="assessment-body">
                    <p className="muted">Measured {displayDate(prediction.measured_on)} · Age {prediction.inputs.age} · {prediction.model}</p>
                    <MeasurementValues values={prediction.inputs} />
                  </div>
                </details>
              ))}
            </div>
          </>
        ) : <EmptyState icon={ClipboardDocumentListIcon} title="No diabetes predictions saved yet" />}
      </section>
    </div>
  );
}

export function FamilyPanel({ patient, onChange, readOnly }) {
  const action = useAction();
  const endpoint = "/patients/" + patient.id + "/family";

  function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const age = values.get("age_at_diagnosis");
    const body = {
      relationship: values.get("relationship"),
      condition: values.get("condition"),
      age_at_diagnosis: age === "" ? null : Number(age),
    };
    action.run(async () => {
      const { family_member } = await request(endpoint, { method: "POST", body });
      onChange((record) => ({ ...record, family_history: [...record.family_history, family_member] }));
      form.reset();
    });
  }

  return (
    <div className="panel-stack">
      {!readOnly && <section className="surface">
        <h2>Add family history</h2>
        <form onSubmit={submit} className="form-stack">
          <div className="form-grid measurements-grid">
            <label>Relationship<select name="relationship" defaultValue="" required>
              <option value="" disabled>Select a relationship</option>
              {relationships.map((label) => <option key={label}>{label}</option>)}
            </select></label>
            <label>Reported condition<input name="condition" maxLength={120} required /></label>
            <label>Age at diagnosis (optional)<input name="age_at_diagnosis" type="number" min={0} max={130} /></label>
          </div>
          <div><button className="button primary" disabled={action.busy}><PlusIcon aria-hidden="true" /> Save family history</button></div>
        </form>
      </section>}
      <section className="surface">
        <h2>Recorded family history</h2>
        <ErrorMessage message={action.error} />
        {patient.family_history.length ? (
          <div className="panel-stack">
            {patient.family_history.map((member) => (
              <article className="inner-card split-card" key={member.id}>
                <div><h3>{member.relationship}</h3>
                  <p className="muted">{member.condition}{member.age_at_diagnosis != null && " · Diagnosed at age " + member.age_at_diagnosis}</p></div>
                {!readOnly && <button className="button danger-quiet" disabled={action.busy} onClick={() => {
                  if (!window.confirm("Remove this family history entry?")) return;
                  action.run(async () => {
                    await request(endpoint + "/" + member.id, { method: "DELETE" });
                    onChange((record) => ({ ...record, family_history: record.family_history.filter(({ id }) => id !== member.id) }));
                  });
                }}>Remove</button>}
              </article>
            ))}
          </div>
        ) : <EmptyState icon={UserGroupIcon} title="No family history recorded" />}
      </section>
    </div>
  );
}

function Evidence({ evidence }) {
  if (!evidence) return <p className="muted">This entry needs a confirmed ClinVar reference.</p>;
  return (
    <div className="evidence">
      <h3>{evidence.title}</h3>
      <div className="evidence-tags">
        <span>{evidence.classification || "No germline classification"}</span>
        <span>{evidence.review_stars} of 4 review stars</span>
      </div>
      <dl className="detail-grid evidence-grid">
        <div><dt>Review status</dt><dd>{evidence.review_status || "Not available"}</dd></div>
        <div><dt>Evidence retrieved</dt><dd>{displayDate(evidence.retrieved_at)}</dd></div>
      </dl>
      {!!evidence.condition_reviews?.length && <details className="condition-reviews">
        <summary>Condition-specific evidence</summary>
        <ul>
          {evidence.condition_reviews.map((condition, index) => (
            <li key={condition.source_url || index}>
              {condition.source_url ? <a href={condition.source_url} target="_blank" rel="noreferrer">{condition.conditions.join(", ")}</a>
                : <strong>{condition.conditions.join(", ")}</strong>}
              <span>{condition.classifications.join(", ") || "No germline classification listed"}
                {condition.review_status && " · " + condition.review_status}</span>
            </li>
          ))}
        </ul>
      </details>}
      <a className="text-link" href={evidence.source_url} target="_blank" rel="noreferrer">
        ClinVar {evidence.accession} <ArrowTopRightOnSquareIcon aria-hidden="true" />
      </a>
    </div>
  );
}

function AddVariant({ patientId, onAdd }) {
  const [variationId, setVariationId] = useState("");
  const [preview, setPreview] = useState(null);
  const action = useAction();

  function lookup(event) {
    event.preventDefault();
    setPreview(null);
    action.run(async () => setPreview(await request("/variants/lookup/" + Number(variationId))));
  }

  function save(event) {
    event.preventDefault();
    const zygosity = new FormData(event.currentTarget).get("zygosity");
    action.run(async () => {
      const { variant } = await request("/variants", { method: "POST",
        body: { patient_id: patientId, lookup_token: preview.lookup_token, zygosity } });
      onAdd(variant);
      setVariationId("");
      setPreview(null);
    });
  }

  return (
    <section className="surface">
      <h2>Add a genetic variant</h2>
      <p className="muted">Enter the ClinVar Variation ID for an exact variant from the patient’s lab report.</p>
      <form onSubmit={lookup} className="inline-form">
        <label>ClinVar Variation ID<input name="variation-id" type="number" min={1} max={2147483647}
          required value={variationId} disabled={action.busy} onChange={(event) => {
            setVariationId(event.target.value);
            setPreview(null);
          }} /></label>
        <button className="button secondary" disabled={action.busy}>{action.busy && !preview ? "Looking up…" : "Look up variant"}</button>
      </form>
      <ErrorMessage message={action.error} />
      {preview && (
        <div className="inner-card variant-preview">
          <Evidence evidence={preview.evidence} />
          <form className="form-stack" onSubmit={save}>
            <label>Zygosity from lab report
              <select name="zygosity" defaultValue="" required>
                <option value="" disabled>Select zygosity</option>
                {zygosityOptions.map((option) => <option key={option}>{option}</option>)}
              </select>
            </label>
            <label className="checkbox-label"><input type="checkbox" required /> This exact variant matches the lab report.</label>
            <div><button className="button primary" disabled={action.busy}>{action.busy ? "Saving…" : "Confirm and add variant"}</button></div>
          </form>
        </div>
      )}
    </section>
  );
}

function VariantCard({ variant, onChange, readOnly }) {
  const action = useAction();

  function update(event) {
    event.preventDefault();
    const zygosity = new FormData(event.currentTarget).get("zygosity");
    action.run(async () => {
      const response = await request("/variants/" + variant.id, { method: "PATCH", body: { zygosity } });
      onChange(response.variant);
    });
  }

  return (
    <article className="inner-card">
      {variant.evidence ? <Evidence evidence={variant.evidence} /> : <><h3>{variant.gene} · {variant.mutation}</h3><Evidence /></>}
      <ErrorMessage message={action.error} />
      {readOnly && variant.zygosity && <p className="muted">Zygosity · {variant.zygosity}</p>}
      {!readOnly && <div className="variant-controls">
        {variant.evidence && <>
          <form className="inline-form" onSubmit={update}>
            <label>Zygosity<select name="zygosity" defaultValue={variant.zygosity}>
              {zygosityOptions.map((option) => <option key={option}>{option}</option>)}
            </select></label>
            <button className="button secondary" disabled={action.busy}>Save zygosity</button>
          </form>
          <button className="button secondary" disabled={action.busy} onClick={() => action.run(async () => {
            const response = await request("/variants/" + variant.id + "/refresh", { method: "POST" });
            onChange(response.variant);
          })}>Refresh evidence</button>
        </>}
        <button className="button danger-quiet" disabled={action.busy} onClick={() => {
          if (!window.confirm("Remove this variant from the patient record? Saved reviews will stay in history.")) return;
          action.run(async () => {
            await request("/variants/" + variant.id, { method: "DELETE" });
            onChange(null);
          });
        }}>Remove</button>
      </div>}
    </article>
  );
}

export function VariantPanel({ patient, onChange, readOnly }) {
  return (
    <div className="panel-stack">
      {!readOnly && <AddVariant patientId={patient.id} onAdd={(variant) =>
        onChange((record) => ({ ...record, variants: [...record.variants, variant] }))} />}
      <section className="surface">
        <h2>Recorded variants</h2>
        {patient.variants.length ? (
          <div className="panel-stack">
            {patient.variants.map((variant) => <VariantCard key={variant.id} variant={variant} readOnly={readOnly}
              onChange={(replacement) => onChange((record) => ({ ...record, variants: replacement
                ? record.variants.map((row) => row.id === variant.id ? replacement : row)
                : record.variants.filter((row) => row.id !== variant.id) }))} />)}
          </div>
        ) : <EmptyState icon={FingerPrintIcon} title="No genetic variants recorded" />}
      </section>
    </div>
  );
}

export function AssessmentPanel({ patient, onChange, readOnly, onAddVariant }) {
  const action = useAction();
  const latest = patient.assessments[0];
  const changed = latest && (latest.findings.length !== patient.variants.length || latest.findings.some((finding) => {
    const current = patient.variants.find((variant) => variant.id === finding.id);
    return !current || current.zygosity !== finding.zygosity ||
      current.evidence?.retrieved_at !== finding.evidence?.retrieved_at;
  }));

  return (
    <div className="panel-stack">
      <section className="surface">
        <div className="section-head">
          <div><h2>Genetic review</h2>
            <p className="muted">See what’s known about the DNA changes saved on this record.</p></div>
          {!readOnly && (patient.variants.length
            ? <button className="button primary" disabled={action.busy} onClick={() => action.run(async () => {
              const { assessment } = await request("/analysis/predict", { method: "POST", body: { patient_id: patient.id } });
              onChange((record) => ({ ...record, assessments: [assessment, ...record.assessments] }));
            })}>{action.busy ? "Reviewing…" : "Run genetic review"}</button>
            : <button className="button secondary" onClick={onAddVariant}>Add a variant</button>)}
        </div>
        <p className="clinical-note">A doctor can explain what these findings mean for the patient’s health.</p>
        {changed && <p className="clinical-note" role="status">The DNA changes on this record have changed since the last review.</p>}
        <ErrorMessage message={action.error} />
      </section>
      <section className="surface">
        <h2>Review history</h2>
        {patient.assessments.length ? <div className="panel-stack">
          {patient.assessments.map((result, index) => (
            <details className="assessment" key={result.id} open={index === 0 ? true : undefined}>
              <summary><span><strong>
                <time dateTime={result.created_at}>{reviewTimeFormat.format(new Date(result.created_at))}</time>
              </strong>
                <small>{result.findings.length} {result.findings.length === 1 ? "DNA change" : "DNA changes"} checked</small></span>
                <AssessmentBadge status={result.status} /></summary>
              <div className="assessment-body">
                <p className="clinical-note">
                  {reviewSummaries[result.status]}
                  {result.status === "finding" && result.counts?.uncertain > 0 && " Some changes still need more information."}
                </p>
                {result.findings.map((finding, position) => (
                  <article className="inner-card" key={finding.id}>
                    <h3>DNA change {position + 1}</h3>
                    <p className="finding-reason">{changeSummaries[finding.status]}</p>
                    <details className="review-source">
                      <summary>View source details</summary>
                      <div className="review-source-content">
                        {finding.zygosity && <p className="muted">Zygosity · {finding.zygosity}</p>}
                        <p className="muted">{finding.reason}</p>
                        {finding.evidence ? <Evidence evidence={finding.evidence} /> : <h3>{finding.gene} · {finding.mutation}</h3>}
                      </div>
                    </details>
                  </article>
                ))}
              </div>
            </details>
          ))}
        </div> : <EmptyState icon={FingerPrintIcon} title="No reviews saved yet"
          description={readOnly ? "A saved review from your doctor will appear here." : "Save a DNA change from a lab report to run a review."} />}
      </section>
    </div>
  );
}
