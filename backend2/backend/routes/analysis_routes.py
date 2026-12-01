from flask import Blueprint, abort, current_app

from database.db import db
from models.analysis import DiabetesPrediction, GeneticAssessment
from models.patient import MEASUREMENTS, Measurement
from services.analysis_service import review_variants
from services.ml_model import DiabetesModelUnavailable, predict_diabetes
from utils.auth_utils import accessible_patient, record_event, require_user
from utils.response_utils import int_field, json_object, number_field

analysis_bp = Blueprint("analysis", __name__)


@analysis_bp.post("/predict")
@require_user("doctor")
def analyze_patient():
    patient_id = int_field(json_object(), "patient_id", "Patient ID", 1, 2_147_483_647)
    patient = accessible_patient(patient_id)
    if not patient.variants:
        abort(422, "Add at least one variant from a lab report before running a genetic review.")
    assessment = GeneticAssessment(patient_id=patient_id, result=review_variants(patient.variants))
    db.session.add(assessment)
    record_event(patient_id, "genetic_review_saved")
    db.session.commit()
    return {"assessment": assessment.to_dict()}, 201


@analysis_bp.post("/diabetes")
@require_user("doctor")
def run_diabetes_prediction():
    payload = json_object()
    patient_id = int_field(payload, "patient_id", "Patient ID", 1, 2_147_483_647)
    accessible_patient(patient_id)
    measurement_id = int_field(payload, "measurement_id", "Measurement ID", 1, 2_147_483_647)
    measurement = Measurement.query.filter_by(id=measurement_id, patient_id=patient_id).first_or_404(
        description="Measurement record not found.",
    )
    age = int_field(payload, "age", "Age at measurement", 0, 130)
    missing = [label for key, (label, _) in MEASUREMENTS.items() if measurement.values.get(key) is None]
    if missing:
        abort(422, "Complete the measurement record before predicting. Missing: " + ", ".join(missing) + ".")

    inputs = {
        key: number_field(measurement.values[key], label, maximum)
        for key, (label, maximum) in MEASUREMENTS.items()
    }
    inputs["age"] = age
    try:
        result = predict_diabetes(inputs)
    except DiabetesModelUnavailable as error:
        if error.__cause__ is not None:
            current_app.logger.warning("Diabetes inference failed: %s", type(error.__cause__).__name__)
        abort(503, str(error))

    prediction = DiabetesPrediction(
        patient_id=patient_id,
        measurement_id=measurement_id,
        result={**result, "inputs": inputs, "measured_on": measurement.measured_on.isoformat()},
    )
    db.session.add(prediction)
    record_event(patient_id, "diabetes_prediction_saved")
    db.session.commit()
    return {"prediction": prediction.to_dict()}, 201
