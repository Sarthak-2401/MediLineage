from datetime import date

from flask import Blueprint, abort, g, request
from sqlalchemy import delete

from database.db import db
from models.analysis import GeneticAssessment
from models.patient import ArchivedPatient, DoctorAccess, FamilyHistory, Measurement, Patient, PatientAccount, PatientInvite
from utils.auth_utils import accessible_patient, record_event, require_user
from utils.response_utils import int_field, json_object, number_field, text_field

patient_bp = Blueprint("patients", __name__)

MEASUREMENTS = {
    "glucose": ("Glucose", 1000),
    "blood_pressure": ("Diastolic blood pressure", 250),
    "insulin": ("Insulin", 2000),
    "bmi": ("BMI", 150),
    "skin_thickness": ("Skin thickness", 150),
}
FAMILY_RELATIONSHIPS = {
    "Mother", "Father", "Sibling", "Child", "Maternal grandparent",
    "Paternal grandparent", "Aunt or uncle", "Other relative",
}


def profile(payload):
    return {
        "name": text_field(payload, "name", "Name", 120),
        "age": int_field(payload, "age", "Age", 0, 130),
        "gender": text_field(payload, "gender", "Gender", 20),
        "condition": text_field(payload, "condition", "Condition", 250, required=False),
    }


def saved(patient_id, event):
    record_event(patient_id, event)
    db.session.commit()


def record_detail(patient):
    patient_id = patient.id
    return {
        **patient.to_dict(),
        "has_account": db.session.get(PatientAccount, patient_id) is not None,
        "measurements": [
            row.to_dict() for row in Measurement.query.filter_by(patient_id=patient_id)
            .order_by(Measurement.measured_on.desc(), Measurement.id.desc())
        ],
        "variants": [variant.to_dict() for variant in sorted(patient.variants, key=lambda variant: variant.id)],
        "family_history": [
            row.to_dict() for row in FamilyHistory.query.filter_by(patient_id=patient_id).order_by(FamilyHistory.id)
        ],
        "assessments": [
            row.to_dict() for row in GeneticAssessment.query.filter_by(patient_id=patient_id)
            .order_by(GeneticAssessment.id.desc())
        ],
    }


@patient_bp.get("")
@require_user("doctor")
def get_patients():
    records = (
        db.session.query(Patient, ArchivedPatient.patient_id)
        .join(DoctorAccess, DoctorAccess.patient_id == Patient.id)
        .outerjoin(ArchivedPatient, ArchivedPatient.patient_id == Patient.id)
        .filter(DoctorAccess.doctor_id == g.user.id)
        .order_by(Patient.name, Patient.id)
    )
    if request.args.get("archived") != "1":
        records = records.filter(ArchivedPatient.patient_id.is_(None))
    latest_ids = (
        db.session.query(db.func.max(GeneticAssessment.id))
        .join(DoctorAccess, DoctorAccess.patient_id == GeneticAssessment.patient_id)
        .filter(DoctorAccess.doctor_id == g.user.id)
        .group_by(GeneticAssessment.patient_id)
        .scalar_subquery()
    )
    results = {
        row.patient_id: row.result["status"]
        for row in GeneticAssessment.query.filter(GeneticAssessment.id.in_(latest_ids))
    }
    return {
        "patients": [
            {**patient.to_dict(), "archived": archived_id is not None, "assessment_status": results.get(patient.id)}
            for patient, archived_id in records
        ],
    }


@patient_bp.post("")
@require_user("doctor")
def add_patient():
    patient = Patient(**profile(json_object()))
    db.session.add(patient)
    db.session.flush()
    db.session.add(DoctorAccess(doctor_id=g.user.id, patient_id=patient.id))
    saved(patient.id, "record_created")
    return {"patient": record_detail(patient)}, 201


@patient_bp.get("/me")
@require_user("patient")
def my_record():
    account = PatientAccount.query.filter_by(user_id=g.user.id).first_or_404(description="No patient record is linked to your account.")
    return {"patient": read_record(account.patient_id)}


def read_record(patient_id):
    patient = accessible_patient(patient_id)
    detail = record_detail(patient)
    saved(patient_id, "record_read")
    return detail


@patient_bp.get("/<int:patient_id>")
@require_user("doctor")
def get_patient(patient_id):
    return {"patient": read_record(patient_id)}


@patient_bp.put("/<int:patient_id>")
@require_user("doctor")
def update_patient(patient_id):
    patient = accessible_patient(patient_id)
    for key, value in profile(json_object()).items():
        setattr(patient, key, value)
    saved(patient_id, "profile_updated")
    return {"patient": record_detail(patient)}


@patient_bp.delete("/<int:patient_id>")
@require_user("doctor")
def archive_patient(patient_id):
    accessible_patient(patient_id)
    db.session.add(ArchivedPatient(patient_id=patient_id))
    db.session.execute(delete(PatientInvite).where(PatientInvite.patient_id == patient_id))
    saved(patient_id, "record_archived")
    return {"id": patient_id}


@patient_bp.post("/<int:patient_id>/restore")
@require_user("doctor")
def restore_patient(patient_id):
    accessible_patient(patient_id, include_archived=True)
    archive = db.session.get(ArchivedPatient, patient_id)
    if archive:
        db.session.delete(archive)
        saved(patient_id, "record_restored")
    return {"id": patient_id}


@patient_bp.post("/<int:patient_id>/measurements")
@require_user("doctor")
def add_measurement(patient_id):
    accessible_patient(patient_id)
    payload = json_object()
    try:
        measured_on = date.fromisoformat(text_field(payload, "measured_on", "Date", 10))
    except ValueError:
        abort(400, "Enter a valid measurement date.")
    if measured_on > date.today():
        abort(400, "Measurement dates cannot be in the future.")

    values = {
        key: number_field(payload[key], label, maximum)
        for key, (label, maximum) in MEASUREMENTS.items()
        if payload.get(key) is not None
    }
    if not values:
        abort(400, "Enter at least one measurement.")
    row = Measurement(patient_id=patient_id, measured_on=measured_on, values=values)
    db.session.add(row)
    saved(patient_id, "measurements_added")
    return {"measurement": row.to_dict()}, 201


@patient_bp.post("/<int:patient_id>/family")
@require_user("doctor")
def add_family_history(patient_id):
    accessible_patient(patient_id)
    payload = json_object()
    relationship = text_field(payload, "relationship", "Relationship", 40)
    if relationship not in FAMILY_RELATIONSHIPS:
        abort(400, "Select a family relationship.")
    condition = text_field(payload, "condition", "Condition", 120)
    age = None if payload.get("age_at_diagnosis") is None else int_field(
        payload, "age_at_diagnosis", "Age at diagnosis", 0, 130,
    )
    row = FamilyHistory(patient_id=patient_id, relationship=relationship, condition=condition, age_at_diagnosis=age)
    db.session.add(row)
    saved(patient_id, "family_history_added")
    return {"family_member": row.to_dict()}, 201


@patient_bp.delete("/<int:patient_id>/family/<int:entry_id>")
@require_user("doctor")
def remove_family_history(patient_id, entry_id):
    accessible_patient(patient_id)
    row = FamilyHistory.query.filter_by(id=entry_id, patient_id=patient_id).first_or_404(
        description="Family history entry not found.",
    )
    db.session.delete(row)
    saved(patient_id, "family_history_removed")
    return {"id": entry_id}
