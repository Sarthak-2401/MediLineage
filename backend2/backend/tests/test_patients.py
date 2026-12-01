import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from warnings import catch_warnings, simplefilter

from flask_bcrypt import generate_password_hash
from sqlalchemy.pool import NullPool

from app import create_app
from database.db import db
from models.user import User
from services.clinvar import ClinVarUnavailable, VariantNotFound, parse_record
from services.ml_model import load_pipeline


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

    def login(self, username, role="doctor"):
        response = self.call("POST", "/auth/login", {"username": username, "password": PASSWORD, "role": role})
        assert response.status_code == 200, response.json
        assert response.json["user"]["role"] == role, response.json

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

    def create_patient_login(self, patient_id, username):
        response = self.doctor.call("POST", f"/auth/patient-accounts/{patient_id}", {
            "username": username, "email": username + "@example.test", "password": PASSWORD,
            "role": "doctor",
        })
        self.assertEqual(response.status_code, 201, response.json)
        self.assertEqual(response.json, {"username": username})
        account = Client(self.app)
        account.login(username, "patient")
        return account

    def test_original_diabetes_model_saves_prediction_and_inputs(self):
        patient_id = self.doctor.add_patient()
        readings = {"glucose": 120, "blood_pressure": 70, "skin_thickness": 20, "insulin": 80, "bmi": 25}
        row = self.doctor.call("POST", f"/patients/{patient_id}/measurements", {
            **readings, "measured_on": "2025-08-25",
        })
        self.assertEqual(row.status_code, 201, row.json)
        measurement_id = row.json["measurement"]["id"]

        result = self.doctor.call("POST", "/analysis/diabetes", {
            "patient_id": patient_id, "measurement_id": measurement_id, "age": 35,
        })
        self.assertEqual(result.status_code, 201, result.json)
        prediction = result.json["prediction"]
        scaler, model = load_pipeline()
        with catch_warnings():
            simplefilter("ignore", UserWarning)
            legacy_input = scaler.transform([[120, 70, 20, 80, 25, 35]])
        legacy_score = float(model.predict(legacy_input, verbose=0)[0][0]) * 100
        self.assertAlmostEqual(prediction["probability"], legacy_score, places=4)
        self.assertEqual(prediction["outcome"], int(legacy_score > 50))
        self.assertEqual(prediction["model"], "diabetes_model.keras")
        self.assertEqual(prediction["inputs"], {**readings, "age": 35})
        self.assertEqual(prediction["measured_on"], "2025-08-25")

        self.create_patient_login(patient_id, "diabetes_patient")
        restarted = Client(create_app(self.config))
        restarted.login("diabetes_patient", "patient")
        record = restarted.call("GET", "/patients/me").json["patient"]
        self.assertEqual(record["diabetes_predictions"], [prediction])
        self.assertEqual(record["assessments"], [])
        self.assertEqual(restarted.call("POST", "/analysis/diabetes", {
            "patient_id": patient_id, "measurement_id": measurement_id, "age": 35,
        }).status_code, 403)

    def test_diabetes_prediction_requires_complete_owned_measurement(self):
        patient_id = self.doctor.add_patient()
        other_id = self.doctor.add_patient(name="Another Example")
        partial = self.doctor.call("POST", f"/patients/{patient_id}/measurements", {
            "measured_on": "2025-08-25", "glucose": 120,
        }).json["measurement"]
        payload = {"patient_id": patient_id, "measurement_id": partial["id"], "age": 35}

        incomplete = self.doctor.call("POST", "/analysis/diabetes", payload)
        self.assertEqual(incomplete.status_code, 422)
        self.assertIn("Skin thickness", incomplete.json["error"])
        self.assertEqual(self.doctor.call("POST", "/analysis/diabetes", {**payload, "patient_id": other_id}).status_code, 404)
        other_doctor = Client(self.app)
        other_doctor.login("doctor2")
        self.assertEqual(other_doctor.call("POST", "/analysis/diabetes", payload).status_code, 404)
        record = self.doctor.call("GET", f"/patients/{patient_id}").json["patient"]
        self.assertEqual(record["diabetes_predictions"], [])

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
        account = self.create_patient_login(own, "patient1")
        second = self.create_patient_login(other, "patient2")
        another_doctor = Client(self.app)
        another_doctor.login("doctor2")
        self.assertEqual(another_doctor.call("GET", "/patients").json["patients"], [])
        self.assertEqual(another_doctor.call("GET", f"/patients/{own}").status_code, 404)
        self.assertEqual(another_doctor.call("POST", "/analysis/predict", {"patient_id": own}).status_code, 404)
        self.assertEqual(account.call("GET", "/patients/me").json["patient"]["id"], own)
        self.assertEqual(second.call("GET", "/patients/me").json["patient"]["id"], other)
        self.assertEqual(second.call("GET", f"/patients/{own}").status_code, 403)
        self.assertEqual(account.call("PUT", f"/patients/{own}", PROFILE).status_code, 403)
        self.assertEqual(account.call("GET", "/patients").status_code, 403)
        self.assertEqual(account.call("POST", f"/auth/patient-accounts/{other}").status_code, 403)

        cookie = account.client.get_cookie("session").value
        self.assertEqual(account.call("POST", "/auth/logout").status_code, 200)
        replay = self.app.test_client()
        replay.set_cookie("session", cookie)
        self.assertEqual(replay.get("/api/patients/me").status_code, 401)

    def test_login_role_matches_the_account(self):
        patient_id = self.doctor.add_patient()
        self.create_patient_login(patient_id, "patient1")
        visitor = Client(self.app)
        for username, role in (("doctor1", "patient"), ("patient1", "doctor")):
            response = visitor.call("POST", "/auth/login", {"username": username, "password": PASSWORD, "role": role})
            self.assertEqual(response.status_code, 401)
            self.assertIsNone(visitor.call("GET", "/auth/session").json["user"])
        visitor.login("patient1", "patient")
        self.assertEqual(visitor.call("GET", "/patients/me").json["patient"]["id"], patient_id)

    def test_doctor_registration_signs_in_without_existing_record_access(self):
        patient_id = self.doctor.add_patient()
        visitor = Client(self.app)
        credentials = {"username": "NewDoctor", "email": "new@example.test", "password": PASSWORD, "role": "patient"}
        response = visitor.call("POST", "/auth/register-doctor", credentials)
        self.assertEqual(response.status_code, 201, response.json)
        self.assertEqual(response.json["user"]["username"], "newdoctor")
        self.assertEqual(response.json["user"]["role"], "doctor")
        self.assertEqual(visitor.call("GET", "/patients").json["patients"], [])
        self.assertEqual(visitor.call("GET", f"/patients/{patient_id}").status_code, 404)
        self.assertEqual(visitor.call("POST", "/auth/logout").status_code, 200)
        self.assertEqual(visitor.call("POST", "/auth/register-doctor", credentials).status_code, 409)
        visitor.login("newdoctor")

    def test_shared_review_id_allows_only_read_only_doctor_access(self):
        patient_id = self.doctor.add_patient()
        path = f"/patients/{patient_id}"
        patient = self.create_patient_login(patient_id, "patient1")
        colleague = Client(self.app)
        colleague.login("doctor2")
        issued = self.doctor.call("POST", path + "/review-id")
        self.assertEqual(issued.status_code, 201, issued.json)
        review_id = issued.json["review_id"]
        self.assertRegex(review_id, r"^ML-[0-9a-f]{32}$")
        self.assertEqual(self.doctor.call("GET", path).json["patient"]["review_id"], review_id)
        self.assertEqual(self.doctor.call("POST", path + "/review-id").json["review_id"], review_id)
        self.assertNotIn("review_id", patient.call("GET", "/patients/me").json["patient"])

        self.assertEqual(patient.call("POST", "/patients/review", {"review_id": review_id}).status_code, 403)
        self.assertEqual(colleague.call("POST", "/patients/review", {"review_id": str(patient_id)}).status_code, 400)
        response = colleague.call("POST", "/patients/review", {"review_id": review_id.upper()})
        self.assertEqual(response.status_code, 200, response.json)
        record = response.json["patient"]
        self.assertEqual(record["name"], PROFILE["name"])
        self.assertNotIn("review_id", record)
        self.assertNotIn("patient_username", record)
        self.assertEqual(colleague.call("GET", path).status_code, 404)
        self.assertEqual(colleague.call("PUT", path, PROFILE).status_code, 404)
        self.assertEqual(colleague.call("POST", f"/auth/patient-accounts/{patient_id}").status_code, 404)
        self.assertEqual(colleague.call("DELETE", path + "/review-id").status_code, 404)

    def test_disabling_sharing_or_archiving_revokes_the_review_id(self):
        patient_id = self.doctor.add_patient()
        path = f"/patients/{patient_id}"
        colleague = Client(self.app)
        colleague.login("doctor2")
        old_id = self.doctor.call("POST", path + "/review-id").json["review_id"]
        self.assertEqual(self.doctor.call("DELETE", path + "/review-id").status_code, 200)
        self.assertEqual(colleague.call("POST", "/patients/review", {"review_id": old_id}).status_code, 404)
        new_id = self.doctor.call("POST", path + "/review-id").json["review_id"]
        self.assertNotEqual(old_id, new_id)
        self.assertEqual(self.doctor.call("DELETE", path).status_code, 200)
        self.assertEqual(self.doctor.call("POST", path + "/restore").status_code, 200)
        self.assertEqual(colleague.call("POST", "/patients/review", {"review_id": new_id}).status_code, 404)

    def test_patient_login_setup_requires_assigned_doctor_and_links_one_account(self):
        patient_id = self.doctor.add_patient()
        path = f"/auth/patient-accounts/{patient_id}"
        credentials = {"username": "patient1", "email": "patient1@example.test", "password": PASSWORD}
        visitor = Client(self.app)
        another_doctor = Client(self.app)
        another_doctor.login("doctor2")
        self.assertEqual(visitor.call("POST", path, credentials).status_code, 401)
        self.assertEqual(another_doctor.call("POST", path, credentials).status_code, 404)
        self.assertEqual(self.doctor.call("POST", path, credentials).status_code, 201)
        self.assertEqual(self.doctor.call("POST", path, credentials).status_code, 409)
        self.assertEqual(self.doctor.call("GET", "/auth/session").json["user"]["role"], "doctor")
        record = self.doctor.call("GET", f"/patients/{patient_id}").json["patient"]
        self.assertEqual(record["patient_username"], "patient1")
        self.assertEqual(visitor.call("POST", "/auth/activate", credentials).status_code, 404)
        self.assertEqual(self.doctor.call("POST", f"/auth/invite/{patient_id}").status_code, 404)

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
        self.create_patient_login(patient_id, "patient1")

        restarted = create_app(self.config)
        patient = Client(restarted)
        patient.login("patient1", "patient")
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
