import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from flask_bcrypt import generate_password_hash
from sqlalchemy.pool import NullPool

from app import create_app
from database.db import db
from models.user import User
from services.clinvar import ClinVarUnavailable, VariantNotFound, parse_record


def evidence_xml(variation_id, review, classification):
    return f"""
    <ClinVarResult-Set>
      <VariationArchive VariationID="{variation_id}" VariationName="Example lab variant {variation_id}"
        Accession="VCV{variation_id:09}" Version="2">
        <ClassifiedRecord>
          <SimpleAllele><GeneList><Gene Symbol="EXAMPLE" /></GeneList></SimpleAllele>
          <RCVList><RCVAccession Accession="RCV000000001" Version="1"><ClassifiedConditionList>
            <ClassifiedCondition>Example condition</ClassifiedCondition>
          </ClassifiedConditionList><RCVClassifications><GermlineClassification>
            <ReviewStatus>no assertion criteria provided</ReviewStatus>
            <Description>risk factor</Description>
          </GermlineClassification></RCVClassifications></RCVAccession></RCVList>
          <Classifications><GermlineClassification>
            <ReviewStatus>{review}</ReviewStatus>
            <Description DateLastEvaluated="2025-01-01">{classification}</Description>
          </GermlineClassification></Classifications>
        </ClassifiedRecord>
      </VariationArchive>
    </ClinVarResult-Set>
    """


def lookup(variation_id):
    if variation_id == 123:
        return parse_record(evidence_xml(variation_id, "reviewed by expert panel", "Pathogenic"), variation_id)
    if variation_id == 124:
        return parse_record(evidence_xml(variation_id, "criteria provided, conflicting classifications", "Conflicting classifications of pathogenicity"), variation_id)
    if variation_id == 125:
        return parse_record(evidence_xml(variation_id, "criteria provided, single submitter", "Likely pathogenic"), variation_id)
    if variation_id == 126:
        return parse_record(evidence_xml(variation_id, "criteria provided, multiple submitters, no conflicts", "Benign"), variation_id)
    if variation_id == 999:
        raise ClinVarUnavailable("ClinVar is temporarily unavailable.")
    raise VariantNotFound


PASSWORD = "fixture-password-2025"
PROFILE = {"name": "Example Patient", "age": 41, "gender": "Female", "condition": "Example note"}


class Client:
    def __init__(self, app):
        self.client = app.test_client()
        self.token = self.client.get("/api/auth/session").json["csrf_token"]

    def call(self, method, path, data=None):
        response = self.client.open("/api" + path, method=method, json=data, headers={"X-CSRF-Token": self.token})
        if response.json and "csrf_token" in response.json:
            self.token = response.json["csrf_token"]
        return response

    def login(self, username):
        response = self.call("POST", "/auth/login", {"username": username, "password": PASSWORD})
        assert response.status_code == 200, response.json

    def add_patient(self, **changes):
        response = self.call("POST", "/patients", {**PROFILE, **changes})
        assert response.status_code == 201, response.json
        return response.json["patient"]["id"]

    def add_variant(self, patient_id, variation_id):
        preview = self.call("GET", f"/variants/lookup/{variation_id}")
        assert preview.status_code == 200, preview.json
        return self.call("POST", "/variants", {
            "patient_id": patient_id, "lookup_token": preview.json["lookup_token"], "zygosity": "Heterozygous",
        })


class PatientWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.database = Path(self.temporary.name) / "test.db"
        self.config = {
            "TESTING": True, "SECRET_KEY": "tests-only", "CLINVAR_LOOKUP": lookup,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + self.database.as_posix(),
            "SQLALCHEMY_ENGINE_OPTIONS": {"poolclass": NullPool},
        }
        self.app = create_app(self.config)
        with self.app.app_context():
            db.create_all()
            for username in ("doctor1", "doctor2"):
                db.session.add(User(
                    username=username, email=username + "@example.test", role="doctor",
                    password_hash=generate_password_hash(PASSWORD, rounds=4).decode("utf-8"),
                ))
            db.session.commit()
        self.doctor = Client(self.app)
        self.doctor.login("doctor1")

    def activate(self, patient_id, username):
        invitation = self.doctor.call("POST", f"/auth/invite/{patient_id}")
        self.assertEqual(invitation.status_code, 201)
        code = invitation.json["code"]
        account = Client(self.app)
        response = account.call("POST", "/auth/activate", {
            "code": code, "username": username, "email": username + "@example.test", "password": PASSWORD,
            "role": "doctor",
        })
        self.assertEqual(response.status_code, 201, response.json)
        self.assertEqual(response.json["user"]["role"], "patient")
        return account, code

    def test_patient_crud_validation_and_archive(self):
        patient_id = self.doctor.add_patient(age=0)
        self.assertEqual(self.doctor.call("GET", "/patients").json["patients"][0]["age"], 0)
        self.assertEqual(self.doctor.call("POST", "/patients", {**PROFILE, "age": "39"}).status_code, 400)
        update = self.doctor.call("PUT", f"/patients/{patient_id}", {**PROFILE, "name": "Updated Patient"})
        self.assertEqual(update.json["patient"]["name"], "Updated Patient")
        self.assertEqual(self.doctor.call("DELETE", f"/patients/{patient_id}").status_code, 200)
        self.assertEqual(self.doctor.call("GET", "/patients").json, {"patients": []})
        self.assertTrue(self.doctor.call("GET", "/patients?archived=1").json["patients"][0]["archived"])
        self.assertEqual(self.doctor.call("POST", f"/patients/{patient_id}/restore").status_code, 200)
        self.assertEqual(self.doctor.call("GET", f"/patients/{patient_id}").status_code, 200)

    def test_doctor_and_patient_access_and_logout_revocation(self):
        own = self.doctor.add_patient()
        other = self.doctor.add_patient(name="Other Example")
        account, code = self.activate(own, "patient1")
        second, _ = self.activate(other, "patient2")
        another_doctor = Client(self.app)
        another_doctor.login("doctor2")
        self.assertEqual(another_doctor.call("GET", "/patients").json["patients"], [])
        self.assertEqual(another_doctor.call("GET", f"/patients/{own}").status_code, 404)
        self.assertEqual(another_doctor.call("POST", "/analysis/predict", {"patient_id": own}).status_code, 404)
        self.assertEqual(account.call("GET", "/patients/me").json["patient"]["id"], own)
        self.assertEqual(second.call("GET", "/patients/me").json["patient"]["id"], other)
        self.assertEqual(second.call("GET", f"/patients/{own}").status_code, 403)
        self.assertEqual(account.call("PUT", f"/patients/{own}", PROFILE).status_code, 403)
        self.assertEqual(account.call("POST", "/auth/activate", {
            "code": code, "username": "duplicate", "email": "duplicate@example.test", "password": PASSWORD,
        }).status_code, 400)

        cookie = account.client.get_cookie("session").value
        self.assertEqual(account.call("POST", "/auth/logout").status_code, 200)
        replay = self.app.test_client()
        replay.set_cookie("session", cookie)
        self.assertEqual(replay.get("/api/patients/me").status_code, 401)

    def test_csrf_is_required(self):
        self.assertEqual(self.doctor.client.post("/api/patients", json=PROFILE).status_code, 403)
        self.assertEqual(Client(self.app).call("GET", "/patients").status_code, 401)

    def test_measurements_family_and_review_persist_across_app_restart(self):
        patient_id = self.doctor.add_patient()
        path = f"/patients/{patient_id}"
        self.assertEqual(self.doctor.call("POST", path + "/measurements", {"measured_on": "2025-01-01"}).status_code, 400)
        measurement = self.doctor.call("POST", path + "/measurements", {
            "measured_on": "2025-01-01", "glucose": 113, "insulin": 0,
        })
        self.assertEqual(measurement.json["measurement"]["values"], {"glucose": 113, "insulin": 0})
        family = self.doctor.call("POST", path + "/family", {"relationship": "Mother", "condition": "Diabetes"})
        self.assertEqual(family.status_code, 201)
        self.assertEqual(self.doctor.call("POST", "/analysis/predict", {"patient_id": patient_id}).status_code, 422)
        variant = self.doctor.add_variant(patient_id, 123)
        self.assertEqual(variant.status_code, 201, variant.json)
        self.assertEqual(self.doctor.add_variant(patient_id, 123).status_code, 409)
        self.assertEqual(self.doctor.add_variant(patient_id, 124).status_code, 201)

        result = self.doctor.call("POST", "/analysis/predict", {"patient_id": patient_id})
        self.assertEqual(result.status_code, 201, result.json)
        snapshot = result.json["assessment"]
        self.assertEqual(snapshot["counts"], {"finding": 1, "uncertain": 1, "benign": 0})
        self.assertEqual(snapshot["findings"][0]["evidence"]["accession"], "VCV000000123.2")
        self.assertEqual(snapshot["findings"][0]["evidence"]["condition_reviews"][0]["classifications"], ["risk factor"])
        variant_id = variant.json["variant"]["id"]
        self.assertEqual(self.doctor.call("DELETE", f"/variants/{variant_id}").status_code, 200)
        self.activate(patient_id, "patient1")

        restarted = create_app(self.config)
        patient = Client(restarted)
        patient.login("patient1")
        record = patient.call("GET", "/patients/me").json["patient"]
        self.assertEqual(record["assessments"][0], snapshot)
        self.assertEqual(record["measurements"][0]["values"]["glucose"], 113)
        self.assertEqual(record["family_history"][0]["relationship"], "Mother")
        self.assertEqual(len(record["variants"]), 1)

    def test_unreviewed_and_benign_evidence_and_provider_errors(self):
        patient_id = self.doctor.add_patient()
        self.assertEqual(self.doctor.call("GET", "/variants/lookup/999").status_code, 503)
        self.assertEqual(self.doctor.call("GET", "/variants/lookup/998").status_code, 404)
        self.assertEqual(self.doctor.add_variant(patient_id, 125).status_code, 201)
        self.assertEqual(self.doctor.add_variant(patient_id, 126).status_code, 201)
        result = self.doctor.call("POST", "/analysis/predict", {"patient_id": patient_id}).json["assessment"]
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(result["counts"], {"finding": 0, "uncertain": 1, "benign": 1})

    def test_upgrade_retains_the_existing_patient_table(self):
        old = Path(self.temporary.name) / "legacy.db"
        with closing(sqlite3.connect(old)) as database, database:
            database.execute(
                "CREATE TABLE patients (id INTEGER PRIMARY KEY, name VARCHAR(120) NOT NULL, "
                "age INTEGER NOT NULL, gender VARCHAR(20) NOT NULL, condition VARCHAR(250))"
            )
            database.execute("INSERT INTO patients VALUES (42, 'Historical Example', 45, 'Other', NULL)")
        old_app = create_app({**self.config, "SQLALCHEMY_DATABASE_URI": "sqlite:///" + old.as_posix()})
        runner = old_app.test_cli_runner()
        self.assertEqual(runner.invoke(args=["init-db"]).exit_code, 0)
        result = runner.invoke(args=["create-doctor", "reviewer", "reviewer@example.test"], input=f"{PASSWORD}\n{PASSWORD}\n")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(runner.invoke(args=["grant-patient", "reviewer", "42"]).exit_code, 0)
        doctor = Client(old_app)
        doctor.login("reviewer")
        self.assertEqual(doctor.call("GET", "/patients/42").json["patient"]["name"], "Historical Example")
        with old_app.app_context():
            db.engine.dispose()
