import os
import secrets
from datetime import timedelta

from flask import Flask, request
from werkzeug.exceptions import HTTPException

from database.db import db, enforce_sqlite_foreign_keys
from routes.analysis_routes import analysis_bp
from routes.auth_routes import auth_bp, register_auth_commands
from routes.patient_routes import patient_bp
from routes.variant_routes import variant_bp
from utils.auth_utils import load_session


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI=os.getenv("MEDILINEAGE_DATABASE_URL", "sqlite:///medilineage.local.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY=os.getenv("MEDILINEAGE_SECRET_KEY") or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("MEDILINEAGE_SECURE_COOKIE") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if config:
        app.config.update(config)

    db.init_app(app)
    with app.app_context():
        enforce_sqlite_foreign_keys(db.engine)

    app.before_request(load_session)
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(patient_bp, url_prefix="/api/patients")
    app.register_blueprint(variant_bp, url_prefix="/api/variants")
    app.register_blueprint(analysis_bp, url_prefix="/api/analysis")
    register_auth_commands(app)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.errorhandler(HTTPException)
    def api_error(error):
        if request.path.startswith("/api/"):
            return {"error": error.description}, error.code
        return error

    @app.after_request
    def prevent_cache(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.cli.command("init-db")
    def init_db():
        db.create_all()
        print("MediLineage database is ready.")

    return app


if __name__ == "__main__":
    application = create_app()
    with application.app_context():
        db.create_all()
    application.run(host="127.0.0.1", port=5000)
