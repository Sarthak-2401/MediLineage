from flask import Blueprint, abort

from database.db import db
from models.analysis import GeneticAssessment
from services.analysis_service import review_variants
from utils.auth_utils import accessible_patient, record_event, require_user
from utils.response_utils import int_field, json_object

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
