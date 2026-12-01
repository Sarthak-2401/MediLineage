from functools import wraps
from hashlib import sha256
from secrets import compare_digest, token_urlsafe

from flask import abort, g, request, session

from database.db import db
from models.patient import ArchivedPatient, DoctorAccess, Patient, PatientAccount, RecordEvent, utc_now
from models.user import LoginSession, User


def digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def session_token():
    if "csrf" not in session:
        session["csrf"] = token_urlsafe(32)
    return session["csrf"]


def load_session():
    if request.path.startswith("/api/") and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        token = session.get("csrf")
        supplied = request.headers.get("X-CSRF-Token", "")
        if not token or not supplied.isascii() or not compare_digest(token, supplied):
            abort(403, "The session changed. Reload the page and try again.")

    cookie_token = session.get("login")
    active = db.session.get(LoginSession, digest(cookie_token)) if cookie_token else None
    g.user = db.session.get(User, active.user_id) if active and active.expires_at > utc_now() else None


def require_user(role=None):
    def decorate(handler):
        @wraps(handler)
        def wrapped(*args, **kwargs):
            if g.user is None:
                abort(401, "Sign in to continue.")
            if role is not None and g.user.role != role:
                abort(403, "Your account cannot perform this action.")
            return handler(*args, **kwargs)

        return wrapped

    return decorate


def accessible_patient(patient_id, include_archived=False):
    if g.user.role == "doctor":
        access = db.session.get(DoctorAccess, (g.user.id, patient_id))
    else:
        access = PatientAccount.query.filter_by(user_id=g.user.id, patient_id=patient_id).first()

    if not access or (not include_archived and db.session.get(ArchivedPatient, patient_id)):
        abort(404, "Patient record not found.")
    return db.get_or_404(Patient, patient_id)


def record_event(patient_id, action):
    db.session.add(RecordEvent(actor_id=g.user.id, patient_id=patient_id, action=action))
