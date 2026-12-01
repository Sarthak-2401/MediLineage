import re
from datetime import timedelta
from secrets import token_urlsafe

import click
from flask import Blueprint, abort, g, session
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError

from database.db import db
from models.patient import DoctorAccess, Patient, PatientAccount, utc_now
from models.user import LoginSession, User
from utils.auth_utils import accessible_patient, digest, record_event, require_user, session_token
from utils.response_utils import json_object, text_field

auth_bp = Blueprint("auth", __name__)


def account_values(payload):
    username = text_field(payload, "username", "Username", 80).lower()
    email = text_field(payload, "email", "Email", 120).lower()
    password = payload.get("password")
    if not re.fullmatch(r"[a-z0-9_.-]{3,80}", username):
        abort(400, "Use 3–80 letters, numbers, dots, underscores, or dashes for the username.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        abort(400, "Enter a valid email address.")
    if not isinstance(password, str) or len(password) < 12 or len(password.encode("utf-8")) > 72:
        abort(400, "Use at least 12 characters and at most 72 UTF-8 bytes for the password.")
    return username, email, password


def session_payload(user):
    return {"user": user.to_dict() if user else None, "csrf_token": session_token()}


def end_session():
    token = session.get("login")
    if token:
        db.session.execute(delete(LoginSession).where(LoginSession.digest == digest(token)))
    session.clear()


def begin_session(user):
    end_session()
    token = token_urlsafe(32)
    expires = utc_now() + timedelta(hours=8)
    db.session.execute(delete(LoginSession).where(LoginSession.expires_at <= utc_now()))
    db.session.add(LoginSession(digest=digest(token), user_id=user.id, expires_at=expires))
    db.session.commit()
    session.permanent = True
    session["login"] = token
    return session_payload(user)


@auth_bp.get("/session")
def get_session():
    return session_payload(g.user)


@auth_bp.post("/register-doctor")
def register_doctor():
    username, email, password = account_values(json_object())
    user = User(username=username, email=email, role="doctor")
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        abort(409, "That username or email is already in use.")
    return begin_session(user), 201


@auth_bp.post("/login")
def login():
    payload = json_object()
    role = payload.get("role")
    if "role" in payload and role not in ("patient", "doctor"):
        abort(400, "Choose Patient or Doctor to sign in.")

    username = text_field(payload, "username", "Username", 80)
    password = payload.get("password")
    invalid_login = "Check your username, password, and selected account type."
    if not isinstance(password, str) or not 0 < len(password.encode("utf-8")) <= 72:
        abort(401, invalid_login)
    user = User.query.filter(db.func.lower(User.username) == username.lower()).first()
    if not user or (role is not None and user.role != role) or not user.check_password(password):
        abort(401, invalid_login)
    return begin_session(user)


@auth_bp.post("/logout")
def logout():
    end_session()
    db.session.commit()
    return session_payload(None)


@auth_bp.post("/patient-accounts/<int:patient_id>")
@require_user("doctor")
def create_patient_account(patient_id):
    accessible_patient(patient_id)
    if db.session.get(PatientAccount, patient_id):
        abort(409, "This record already has a linked patient account.")

    username, email, password = account_values(json_object())
    user = User(username=username, email=email, role="patient")
    user.set_password(password)
    try:
        db.session.add(user)
        db.session.flush()
        db.session.add(PatientAccount(patient_id=patient_id, user_id=user.id))
        record_event(patient_id, "patient_account_created")
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, "The username, email, or patient account is already in use.")
    return {"username": user.username}, 201


def register_auth_commands(app):
    @app.cli.command("create-doctor")
    @click.argument("username")
    @click.argument("email")
    @click.password_option(confirmation_prompt=True)
    def create_doctor(username, email, password):
        from werkzeug.exceptions import BadRequest

        try:
            username, email, password = account_values(locals())
        except BadRequest as error:
            raise click.ClickException(error.description) from error
        user = User(username=username, email=email, role="doctor")
        user.set_password(password)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError as error:
            db.session.rollback()
            raise click.ClickException("The username or email is already in use.") from error
        click.echo(f"Created doctor account {username}.")

    @app.cli.command("grant-patient")
    @click.argument("username")
    @click.argument("patient_id", type=int)
    def grant_patient(username, patient_id):
        doctor = User.query.filter_by(username=username.lower(), role="doctor").first()
        if not doctor or not db.session.get(Patient, patient_id):
            raise click.ClickException("Doctor or patient not found.")
        if not db.session.get(DoctorAccess, (doctor.id, patient_id)):
            db.session.add(DoctorAccess(doctor_id=doctor.id, patient_id=patient_id))
            db.session.commit()
        click.echo("Patient access granted.")
