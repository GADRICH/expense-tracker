import os

from flask import Flask, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix

from .extensions import csrf, db, limiter, login_manager

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
CSP = ("default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; "
       "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; "
       "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


def create_app(test_config=None):
    app = Flask(__name__)
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            "DATABASE_URL", "sqlite:///" + os.path.join(ROOT, "data", "app.db")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
        RATELIMIT_STORAGE_URI="memory://",
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if test_config:
        app.config.update(test_config)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is not set. Create a .env file or export SECRET_KEY.")
    if os.environ.get("TRUST_PROXY") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    from . import auth, main
    app.register_blueprint(auth.bp)
    app.register_blueprint(main.bp)

    @app.after_request
    def security_headers(resp):
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        if request.is_secure:
            resp.headers["Strict-Transport-Security"] = "max-age=31536000"
        return resp

    messages = {400: "That request couldn't be verified. Go back, refresh the page and try again.",
                404: "We couldn't find that page.",
                429: "Too many attempts. Wait a minute and try again."}
    for code, text in messages.items():
        app.register_error_handler(code, lambda e, c=code, t=text: (render_template("error.html", code=c, text=t), c))

    with app.app_context():
        db.create_all()
    return app
