import secrets
from zoneinfo import ZoneInfo

from flask import Flask, abort, render_template, request, session

from config import Config
from app.extensions import close_db
from app.routes.admin import admin_bp
from app.routes.auth import auth_bp
from app.routes.elections import elections_bp
from app.routes.voting import voting_bp


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True, template_folder="../templates")
    app.config.from_object(Config)
    app.config.from_pyfile("config.py", silent=True)
    if test_config is not None:
        app.config.update(test_config)
    required = ("SECRET_KEY", "DATABASE_USER", "DATABASE_PASSWORD", "DATABASE_NAME",
                "OAUTH_CONSUMER_KEY", "OAUTH_CONSUMER_SECRET")
    missing = [key for key in required if not app.config.get(key) or app.config[key] == "REPLACE_ME"]
    if missing:
        raise RuntimeError("Missing deployment configuration: " + ", ".join(missing))
    ZoneInfo(app.config["VOTING_TIMEZONE"])
    app.teardown_appcontext(close_db)

    @app.context_processor
    def csrf_context():
        def csrf_token():
            if "csrf_token" not in session:
                session["csrf_token"] = secrets.token_urlsafe(32)
            return session["csrf_token"]
        return {"csrf_token": csrf_token}

    @app.before_request
    def verify_csrf():
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            expected = session.get("csrf_token", "")
            submitted = request.form.get("csrf_token", "")
            if not expected or not secrets.compare_digest(expected.encode(), submitted.encode()):
                abort(400, description="Invalid or expired form token. Reload the page and try again.")

    app.register_blueprint(auth_bp)
    app.register_blueprint(elections_bp)
    app.register_blueprint(voting_bp)
    app.register_blueprint(admin_bp)

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("403.html"), 403

    return app
