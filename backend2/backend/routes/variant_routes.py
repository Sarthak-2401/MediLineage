from flask import Blueprint, abort, current_app, g
from itsdangerous import BadData, URLSafeTimedSerializer
from sqlalchemy.exc import IntegrityError

from database.db import db
from models.variant import Variant, VariantReference
from services.clinvar import ClinVarUnavailable, VariantNotFound, fetch_record
from utils.auth_utils import accessible_patient, record_event, require_user
from utils.response_utils import int_field, json_object, text_field

variant_bp = Blueprint("variants", __name__)
ZYGOSITY = {"Heterozygous", "Homozygous", "Hemizygous", "Not reported"}


def lookup_signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="clinvar-preview")


def lookup_record(variation_id):
    provider = current_app.config.get("CLINVAR_LOOKUP", fetch_record)
    try:
        return provider(variation_id)
    except VariantNotFound:
        abort(404, "ClinVar could not find that variation ID.")
    except ClinVarUnavailable as error:
        abort(503, str(error))


@variant_bp.get("/lookup/<int:variation_id>")
@require_user("doctor")
def preview(variation_id):
    if not 0 < variation_id <= 2_147_483_647:
        abort(400, "Enter a valid ClinVar Variation ID.")
    evidence = lookup_record(variation_id)
    token = lookup_signer().dumps({"doctor_id": g.user.id, "evidence": evidence})
    return {"evidence": evidence, "lookup_token": token}


def zygosity_for(payload):
    zygosity = text_field(payload, "zygosity", "Zygosity", 24)
    if zygosity not in ZYGOSITY:
        abort(400, "Select the zygosity from the lab report.")
    return zygosity


def replace_evidence(variant, evidence):
    variant.gene = (", ".join(evidence["genes"]) or "Unspecified")[:120]
    variant.mutation = evidence["title"][:120]
    variant.reference.evidence = evidence


@variant_bp.post("")
@require_user("doctor")
def add_variant():
    payload = json_object()
    patient_id = int_field(payload, "patient_id", "Patient ID", 1, 2_147_483_647)
    patient = accessible_patient(patient_id)
    zygosity = zygosity_for(payload)
    try:
        preview_data = lookup_signer().loads(text_field(payload, "lookup_token", "ClinVar preview", 50_000), max_age=600)
    except BadData:
        abort(400, "Look up the variant again and confirm the ClinVar result.")
    if preview_data["doctor_id"] != g.user.id:
        abort(400, "Look up the variant again in your own session.")
    evidence = preview_data["evidence"]
    if len(patient.variants) >= 50:
        abort(400, "This record supports up to 50 variants.")
    if any(v.reference and v.reference.variation_id == evidence["variation_id"] for v in patient.variants):
        abort(409, "This variant is already on the record.")

    variant = Variant(patient_id=patient_id)
    variant.reference = VariantReference(patient_id=patient_id, variation_id=evidence["variation_id"], zygosity=zygosity)
    replace_evidence(variant, evidence)
    db.session.add(variant)
    record_event(patient_id, "variant_added")
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, "This variant is already on the record.")
    return {"variant": variant.to_dict()}, 201


def editable_variant(variant_id):
    variant = db.session.get(Variant, variant_id)
    if not variant or not variant.patient_id:
        abort(404, "Variant not found.")
    accessible_patient(variant.patient_id)
    return variant


@variant_bp.patch("/<int:variant_id>")
@require_user("doctor")
def update_variant(variant_id):
    variant = editable_variant(variant_id)
    if not variant.reference:
        abort(400, "Add a confirmed ClinVar reference to replace this legacy entry.")
    variant.reference.zygosity = zygosity_for(json_object())
    record_event(variant.patient_id, "variant_updated")
    db.session.commit()
    return {"variant": variant.to_dict()}


@variant_bp.post("/<int:variant_id>/refresh")
@require_user("doctor")
def refresh_variant(variant_id):
    variant = editable_variant(variant_id)
    if not variant.reference:
        abort(400, "This variant has no ClinVar reference to refresh.")
    replace_evidence(variant, lookup_record(variant.reference.variation_id))
    record_event(variant.patient_id, "variant_refreshed")
    db.session.commit()
    return {"variant": variant.to_dict()}


@variant_bp.delete("/<int:variant_id>")
@require_user("doctor")
def remove_variant(variant_id):
    variant = editable_variant(variant_id)
    record_event(variant.patient_id, "variant_removed")
    db.session.delete(variant)
    db.session.commit()
    return {"id": variant_id}
