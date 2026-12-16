"""Authentication: one login page, two roles, two signup journeys."""

from __future__ import annotations

import os

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db
from utils import (
    BENGALURU_AREAS,
    DEFAULT_RESTAURANT_IMAGES,
    FOOD_CATEGORIES,
    is_valid_email,
    is_valid_mobile,
    is_valid_pincode,
    now_str,
    safe_next,
    save_upload,
)

bp = Blueprint("auth", __name__, url_prefix="/auth")


def _redirect_for_user(user):
    if user["role"] == "owner":
        return redirect(url_for("owner.dashboard"))
    return redirect(url_for("customer.home"))


@bp.route("/login", methods=("GET", "POST"))
def login():
    role = request.args.get("role", "customer")
    if role not in ("customer", "owner"):
        role = "customer"

    if session.get("user_id"):
        user = get_db().execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        if user:
            return _redirect_for_user(user)

    if request.method == "POST":
        role = request.form.get("role", "customer")
        if role not in ("customer", "owner"):
            role = "customer"
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        if not email or not password:
            flash("Enter your email and password to continue.", "error")
        else:
            user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
            if not user or not check_password_hash(user["password_hash"], password):
                flash("That email and password combination doesn't match. Try again.", "error")
            elif user["role"] != role:
                other = "Restaurant" if user["role"] == "owner" else "Customer"
                flash(
                    f"This email is registered as a {other} account. Switch the toggle to {other} and try again.",
                    "error",
                )
            else:
                session.clear()
                session["user_id"] = user["id"]
                flash(f"Welcome back, {user['name'].split()[0]}! 👋", "success")
                default = url_for("owner.dashboard") if user["role"] == "owner" else url_for("customer.home")
                return redirect(safe_next(request.args.get("next"), default))

    return render_template(
        "auth/login.html",
        page_title="Log in",
        role=role,
        next=request.args.get("next", ""),
    )


@bp.route("/signup", methods=("GET", "POST"))
def signup_customer():
    """Customer signup, including their first saved delivery address."""
    form = request.form
    if request.method == "POST":
        name = (form.get("name") or "").strip()
        email = (form.get("email") or "").strip().lower()
        mobile = (form.get("mobile") or "").strip()
        password = form.get("password") or ""
        confirm = form.get("confirm") or ""
        label = (form.get("label") or "Home").strip().title()
        house = (form.get("house") or "").strip()
        street = (form.get("street") or "").strip()
        area = (form.get("area") or "").strip()
        city = (form.get("city") or "Bengaluru").strip()
        pincode = (form.get("pincode") or "").strip()

        errors = []
        if len(name) < 2:
            errors.append("Tell us your full name (at least 2 characters).")
        if not is_valid_email(email):
            errors.append("That email doesn't look right. Try something like you@example.com.")
        if not is_valid_mobile(mobile):
            errors.append("Mobile number should be 10 digits and start with 6, 7, 8 or 9.")
        if len(password) < 6:
            errors.append("Password needs at least 6 characters.")
        if password != confirm:
            errors.append("Passwords don't match - give it another go.")
        if not house:
            errors.append("Add your house or flat number.")
        if not street:
            errors.append("Add your street or society name.")
        if not area:
            errors.append("Add your area so we know where to deliver.")
        if not city:
            errors.append("Add your city.")
        if not is_valid_pincode(pincode):
            errors.append("Pincode should be 6 digits.")

        db = get_db()
        if not errors and db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            errors.append("An account with that email already exists. Try logging in instead.")
        if not errors and db.execute("SELECT 1 FROM users WHERE mobile = ?", (mobile,)).fetchone():
            errors.append("That mobile number is already linked to another account.")

        if errors:
            for message in errors:
                flash(message, "error")
        else:
            cur = db.execute(
                "INSERT INTO users (role, name, email, mobile, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                ("customer", name, email, mobile, generate_password_hash(password), now_str()),
            )
            db.execute(
                """INSERT INTO addresses (user_id, label, house, street, area, city, pincode, is_default, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                (cur.lastrowid, label if label in ("Home", "Work", "Other") else "Home",
                 house, street, area, city, pincode, now_str()),
            )
            db.commit()
            session.clear()
            session["user_id"] = cur.lastrowid
            flash("You're in! Your Munchzy account is ready. 🎉", "success")
            return redirect(url_for("customer.home"))

    return render_template(
        "auth/signup_customer.html",
        page_title="Create customer account",
        areas=BENGALURU_AREAS,
        form=form,
    )


@bp.route("/signup/restaurant", methods=("GET", "POST"))
def signup_owner():
    """Restaurant partner signup - also creates the restaurant in one go."""
    form = request.form
    if request.method == "POST":
        name = (form.get("name") or "").strip()
        email = (form.get("email") or "").strip().lower()
        mobile = (form.get("mobile") or "").strip()
        password = form.get("password") or ""
        confirm = form.get("confirm") or ""
        restaurant_name = (form.get("restaurant_name") or "").strip()
        cuisines = (form.get("cuisines") or "").strip()
        description = (form.get("description") or "").strip()
        address = (form.get("address") or "").strip()
        area = (form.get("area") or "").strip()
        city = (form.get("city") or "Bengaluru").strip()
        opening_time = (form.get("opening_time") or "10:00").strip()
        closing_time = (form.get("closing_time") or "23:00").strip()
        veg_type = form.get("veg_type") or "both"
        image_choice = form.get("image_choice") or DEFAULT_RESTAURANT_IMAGES[0][0]

        errors = []
        if len(name) < 2:
            errors.append("Tell us your full name.")
        if not is_valid_email(email):
            errors.append("That email doesn't look right.")
        if not is_valid_mobile(mobile):
            errors.append("Mobile number should be 10 digits and start with 6, 7, 8 or 9.")
        if len(password) < 6:
            errors.append("Password needs at least 6 characters.")
        if password != confirm:
            errors.append("Passwords don't match - give it another go.")
        if len(restaurant_name) < 3:
            errors.append("Give your restaurant a name (at least 3 characters).")
        if not cuisines:
            errors.append("Add at least one cuisine, like 'North Indian, Chinese'.")
        if not address:
            errors.append("Add the restaurant's street address.")
        if not area:
            errors.append("Add the neighbourhood or area.")
        if veg_type not in ("veg", "nonveg", "both"):
            errors.append("Choose veg, non-veg or both.")
        if opening_time == closing_time:
            errors.append("Opening and closing times can't be the same.")

        db = get_db()
        if not errors and db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            errors.append("An account with that email already exists. Try logging in instead.")
        if not errors and db.execute("SELECT 1 FROM users WHERE mobile = ?", (mobile,)).fetchone():
            errors.append("That mobile number is already linked to another account.")

        if errors:
            for message in errors:
                flash(message, "error")
        else:
            uploaded = save_upload(request.files.get("image_file"), "restaurant")
            if request.files.get("image_file") and request.files.get("image_file").filename and not uploaded:
                flash("That image format wasn't supported, so we picked a default image for now.", "info")
            image = uploaded or url_for("static", filename=f"images/{image_choice}")
            if not uploaded and image_choice not in {name for name, _ in DEFAULT_RESTAURANT_IMAGES}:
                image = url_for("static", filename=f"images/{DEFAULT_RESTAURANT_IMAGES[0][0]}")

            user_cur = db.execute(
                "INSERT INTO users (role, name, email, mobile, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                ("owner", name, email, mobile, generate_password_hash(password), now_str()),
            )
            restaurant_cur = db.execute(
                """
                INSERT INTO restaurants
                    (owner_id, name, cuisines, description, address, area, city, rating,
                     rating_count, delivery_time, price_for_two, opening_time, closing_time,
                     veg_type, image, offer, is_open)
                VALUES (?, ?, ?, ?, ?, ?, ?, 4.2, 0, 35, 400, ?, ?, ?, ?, '', 1)
                """,
                (user_cur.lastrowid, restaurant_name, cuisines, description, address,
                 area, city, opening_time, closing_time, veg_type, image),
            )
            for index, category in enumerate(FOOD_CATEGORIES):
                db.execute(
                    "INSERT INTO menu_categories (restaurant_id, name, sort_order) VALUES (?, ?, ?)",
                    (restaurant_cur.lastrowid, category, index),
                )
            db.commit()
            session.clear()
            session["user_id"] = user_cur.lastrowid
            flash("Your kitchen is live on Munchzy! Add your first dishes to start taking orders. 🔥", "success")
            return redirect(url_for("owner.dashboard"))

    return render_template(
        "auth/signup_owner.html",
        page_title="Become a partner",
        areas=BENGALURU_AREAS,
        default_images=DEFAULT_RESTAURANT_IMAGES,
        form=form,
    )


@bp.post("/logout")
def logout():
    session.clear()
    flash("Logged out. Come back hungry!", "info")
    return redirect(url_for("customer.home"))
