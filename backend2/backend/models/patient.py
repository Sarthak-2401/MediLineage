from datetime import datetime, timezone

from database.db import db

MEASUREMENTS = {
    "glucose": ("Glucose", 1000),
    "blood_pressure": ("Diastolic blood pressure", 250),
    "insulin": ("Insulin", 2000),
    "bmi": ("BMI", 150),
    "skin_thickness": ("Skin thickness", 150),
}


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def timestamp(value):
    return value.isoformat(timespec="seconds") + "Z"


class Patient(db.Model):
    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(20), nullable=False)
    condition = db.Column(db.String(250))
    variants = db.relationship("Variant", backref="patient", cascade="all, delete-orphan")

    def to_dict(self):
        return {key: getattr(self, key) for key in ("id", "name", "age", "gender", "condition")}


class DoctorAccess(db.Model):
    doctor_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), primary_key=True)


class PatientAccount(db.Model):
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, unique=True)
    user = db.relationship("User")


class PatientReviewId(db.Model):
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), primary_key=True)
    value = db.Column(db.String(35), nullable=False, unique=True)


class ArchivedPatient(db.Model):
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), primary_key=True)
    archived_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class Measurement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    measured_on = db.Column(db.Date, nullable=False)
    values = db.Column(db.JSON, nullable=False)

    def to_dict(self):
        return {"id": self.id, "measured_on": self.measured_on.isoformat(), "values": self.values}


class FamilyHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    relationship = db.Column(db.String(40), nullable=False)
    condition = db.Column(db.String(120), nullable=False)
    age_at_diagnosis = db.Column(db.Integer)

    def to_dict(self):
        return {
            "id": self.id, "relationship": self.relationship,
            "condition": self.condition, "age_at_diagnosis": self.age_at_diagnosis,
        }


class RecordEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    action = db.Column(db.String(40), nullable=False)
    occurred_at = db.Column(db.DateTime, nullable=False, default=utc_now)
