import { ErrorMessage } from "../UI/Feedback";
import { useAction } from "../../utils/actions";

export default function PatientForm({ patient, onSave, onCancel }) {
  const { busy, error, run } = useAction();

  function submit(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    run(() => onSave({ ...values, age: Number(values.age) }));
  }

  return (
    <form onSubmit={submit} className="form-stack">
      <label>Full name<input name="name" autoComplete="off" maxLength={120} defaultValue={patient?.name} required /></label>
      <div className="form-grid">
        <label>Age<input type="number" name="age" min={0} max={130} defaultValue={patient?.age} required /></label>
        <label>Gender<input name="gender" maxLength={20} defaultValue={patient?.gender} required /></label>
      </div>
      <label>Conditions or clinical notes
        <textarea name="condition" rows={3} maxLength={250} defaultValue={patient?.condition || ""} />
      </label>
      <ErrorMessage message={error} />
      <div className="actions">
        <button className="button primary" disabled={busy}>{busy ? "Saving…" : patient ? "Save changes" : "Create patient"}</button>
        {onCancel && <button className="button secondary" type="button" disabled={busy} onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  );
}
