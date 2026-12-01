from database.db import db
from models.patient import timestamp, utc_now


class GeneticAssessment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    result = db.Column(db.JSON, nullable=False)

    def to_dict(self):
        return {"id": self.id, "created_at": timestamp(self.created_at), **self.result}


class DiabetesPrediction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    measurement_id = db.Column(db.Integer, db.ForeignKey("measurement.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    result = db.Column(db.JSON, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "measurement_id": self.measurement_id,
            "created_at": timestamp(self.created_at),
            **self.result,
        }
