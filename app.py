"""Munchzy - a full-stack food delivery demo built with Flask + SQLite.

Run it with:
    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000
"""

from __future__ import annotations

import os
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, g, jsonify, redirect, render_template, session, url_for

from database import get_db, init_app as init_database, init_db
from utils import (
    ORDER_STEPS,
    PAYMENT_METHODS,
    STATUS_LABELS,
    cart_count_for,
    clock_time,
    csrf_token,
    friendly_time,
    initials,
    inr,
    order_code,
    short_date,
    validate_csrf,
)

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "munchzy-local-dev-key-change-me"),
        DATABASE=os.path.join(app.instance_path, "munchzy.db"),
        UPLOAD_FOLDER=os.path.join(app.static_folder, "uploads"),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5 MB image uploads
        CSRF_ENABLED=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
    )
    app.config.update(DEBUG=os.environ.get("DEBUG", "True").lower() in ("1", "true", "yes"))
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    init_database(app)

    # Blueprints -----------------------------------------------------------
    from routes.api import bp as api_bp
    from routes.auth import bp as auth_bp
    from routes.customer import bp as customer_bp
    from routes.orders import bp as orders_bp
    from routes.restaurant import bp as owner_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(orders_bp)
    app.register_blueprint(owner_bp)
    app.register_blueprint(api_bp)

    # Request lifecycle ----------------------------------------------------
    @app.before_request
    def load_logged_in_user():
        g.user = None
        g.favorite_ids = set()
        user_id = session.get("user_id")
        if user_id:
            user = get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if user:
                g.user = user
                if user["role"] == "customer":
                    rows = get_db().execute(
                        "SELECT restaurant_id FROM favorites WHERE user_id = ?", (user_id,)
                    ).fetchall()
                    g.favorite_ids = {row["restaurant_id"] for row in rows}
            else:
                session.clear()

    @app.before_request
    def protect_from_csrf():
        return validate_csrf()

    @app.context_processor
    def inject_globals():
        user = g.get("user")
        pending = 0
        if user and user["role"] == "owner":
            pending = get_db().execute(
                """SELECT COUNT(*) AS n FROM orders o
                   JOIN restaurants r ON r.id = o.restaurant_id
                   WHERE r.owner_id = ? AND o.status = 'placed'""",
                (user["id"],),
            ).fetchone()["n"]
        return {
            "current_user": user,
            "cart_count": cart_count_for(user["id"]) if user and user["role"] == "customer" else 0,
            "favorite_ids": g.get("favorite_ids", set()),
            "owner_pending_count": pending,
            "csrf_token": csrf_token,
            "now": datetime.now(),
            "status_labels": STATUS_LABELS,
            "order_steps": ORDER_STEPS,
            "payment_methods": PAYMENT_METHODS,
        }

    # Template helpers -----------------------------------------------------
    app.jinja_env.filters.update(
        {
            "inr": inr,
            "friendly_time": friendly_time,
            "short_date": short_date,
            "clock_time": clock_time,
            "initials": initials,
        }
    )
    app.jinja_env.globals.update(
        order_code=order_code,
        order_status_label=lambda status: STATUS_LABELS.get(status, status.title()),
    )

    @app.route("/favicon.ico")
    def favicon():
        return redirect(url_for("static", filename="images/favicon.svg"))

    @app.route("/health")
    def health():
        db = get_db()
        restaurants = db.execute("SELECT COUNT(*) AS n FROM restaurants").fetchone()["n"]
        return jsonify(ok=True, app="Munchzy", restaurants=restaurants)

    # Friendly errors ------------------------------------------------------
    @app.errorhandler(400)
    def bad_request(error):
        return render_template(
            "errors/400.html",
            page_title="That didn't work",
            message=getattr(error, "description", "Something about that request looked off."),
        ), 400

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template(
            "errors/403.html",
            page_title="Not your kitchen",
            message="You don't have permission to open this page.",
        ), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template(
            "errors/404.html",
            page_title="Page not found",
            message="We looked in every kitchen - this page isn't on the menu.",
        ), 404

    @app.errorhandler(413)
    def too_large(_error):
        return render_template(
            "errors/400.html",
            page_title="That file is too big",
            message="Please upload an image smaller than 5 MB.",
        ), 413

    @app.errorhandler(500)
    def server_error(_error):
        return render_template(
            "errors/500.html",
            page_title="Kitchen mishap",
            message="Something burnt in the kitchen. Please try again in a moment.",
        ), 500

    # First run: create schema and load the demo data ---------------------
    with app.app_context():
        init_db()

    return app


app = create_app()


if __name__ == "__main__":
    print("\n  Munchzy is cooking at http://127.0.0.1:5000\n")
    app.run(host="127.0.0.1", port=5000, debug=app.config["DEBUG"])
