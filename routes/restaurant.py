"""Restaurant owner panel: dashboard, menu, orders, reviews and insights."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from database import get_db
from seed_data import image_for_dish
from utils import (
    BENGALURU_AREAS,
    DEFAULT_RESTAURANT_IMAGES,
    FOOD_CATEGORIES,
    STATUS_LABELS,
    log_order_event,
    now_str,
    owner_required,
    safe_next,
    save_upload,
)

bp = Blueprint("owner", __name__, url_prefix="/owner")

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

ACTION_MAP = {
    "placed": [("accepted", "Accept order"), ("cancelled", "Reject")],
    "accepted": [("preparing", "Start preparing"), ("cancelled", "Cancel")],
    "preparing": [("out_for_delivery", "Out for delivery")],
    "out_for_delivery": [("delivered", "Mark delivered")],
}

STATUS_NOTES = {
    "accepted": "Restaurant accepted your order.",
    "preparing": "The kitchen has started preparing your food.",
    "out_for_delivery": "Your order has been handed to the delivery partner.",
    "delivered": "Delivered by the restaurant. Enjoy your meal!",
    "cancelled": "The restaurant couldn't accept this order. Any payment will be refunded.",
}


def _restaurant():
    restaurant = get_db().execute(
        "SELECT * FROM restaurants WHERE owner_id = ?", (g.user["id"],)
    ).fetchone()
    if not restaurant:
        flash("Your restaurant profile is missing. Please contact support.", "error")
        abort(404)
    return restaurant


def _restaurant_stats(restaurant_id: int) -> dict:
    db = get_db()
    today = db.execute(
        """SELECT COUNT(*) AS n, COALESCE(SUM(grand_total), 0) AS revenue
           FROM orders WHERE restaurant_id = ? AND date(created_at) = date('now', 'localtime')
             AND status != 'cancelled'""",
        (restaurant_id,),
    ).fetchone()
    pending = db.execute(
        "SELECT COUNT(*) AS n FROM orders WHERE restaurant_id = ? AND status = 'placed'",
        (restaurant_id,),
    ).fetchone()["n"]
    active = db.execute(
        """SELECT COUNT(*) AS n FROM orders WHERE restaurant_id = ?
           AND status IN ('placed', 'accepted', 'preparing', 'out_for_delivery')""",
        (restaurant_id,),
    ).fetchone()["n"]
    rating = db.execute(
        """SELECT COUNT(*) AS n, COALESCE(AVG(rating), 0) AS avg
           FROM reviews WHERE restaurant_id = ?""",
        (restaurant_id,),
    ).fetchone()
    dishes = db.execute(
        "SELECT COUNT(*) AS n FROM dishes WHERE restaurant_id = ?", (restaurant_id,)
    ).fetchone()["n"]
    return {
        "today_orders": today["n"],
        "today_revenue": today["revenue"],
        "pending_orders": pending,
        "active_orders": active,
        "avg_rating": round(rating["avg"], 1) if rating["n"] else None,
        "review_count": rating["n"],
        "dish_count": dishes,
    }


def _attach_items(order_rows):
    db = get_db()
    result = []
    for row in order_rows:
        order = dict(row)
        order["items"] = db.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (row["id"],)
        ).fetchall()
        order["actions"] = ACTION_MAP.get(row["status"], [])
        result.append(order)
    return result


@bp.route("/")
@owner_required
def dashboard():
    restaurant = _restaurant()
    db = get_db()
    stats = _restaurant_stats(restaurant["id"])
    recent_orders = _attach_items(db.execute(
        """SELECT o.*, u.name AS customer_name, u.mobile AS customer_mobile
           FROM orders o JOIN users u ON u.id = o.user_id
           WHERE o.restaurant_id = ? ORDER BY o.created_at DESC LIMIT 6""",
        (restaurant["id"],),
    ).fetchall())
    recent_reviews = db.execute(
        """SELECT rev.*, u.name AS user_name FROM reviews rev
           JOIN users u ON u.id = rev.user_id
           WHERE rev.restaurant_id = ? ORDER BY rev.created_at DESC LIMIT 3""",
        (restaurant["id"],),
    ).fetchall()
    top_dishes = db.execute(
        """SELECT oi.name, SUM(oi.quantity) AS qty, SUM(oi.quantity * oi.unit_price) AS revenue
           FROM order_items oi JOIN orders o ON o.id = oi.order_id
           WHERE o.restaurant_id = ? AND o.status != 'cancelled'
           GROUP BY oi.name ORDER BY qty DESC LIMIT 5""",
        (restaurant["id"],),
    ).fetchall()
    return render_template(
        "restaurant/dashboard.html",
        page_title="Dashboard",
        body_class="owner-page",
        restaurant=restaurant,
        stats=stats,
        recent_orders=recent_orders,
        recent_reviews=recent_reviews,
        top_dishes=top_dishes,
        nav_active="dashboard",
    )


@bp.post("/toggle-open")
@owner_required
def toggle_open():
    restaurant = _restaurant()
    new_state = 0 if restaurant["is_open"] else 1
    db = get_db()
    db.execute("UPDATE restaurants SET is_open = ? WHERE id = ?", (new_state, restaurant["id"]))
    db.commit()
    flash(
        "Your restaurant is open and accepting orders. 🟢" if new_state
        else "Restaurant marked closed. Your menu is still visible to customers.",
        "success",
    )
    return redirect(safe_next(request.form.get("next"), url_for("owner.dashboard")))


# ---------------------------------------------------------------------------
# Menu management
# ---------------------------------------------------------------------------


@bp.route("/menu")
@owner_required
def menu():
    restaurant = _restaurant()
    db = get_db()
    categories = db.execute(
        "SELECT * FROM menu_categories WHERE restaurant_id = ? ORDER BY sort_order, name",
        (restaurant["id"],),
    ).fetchall()
    dishes = db.execute(
        """SELECT * FROM dishes WHERE restaurant_id = ?
           ORDER BY category, name""",
        (restaurant["id"],),
    ).fetchall()
    dish_counts = {}
    for dish in dishes:
        dish_counts[dish["category"]] = dish_counts.get(dish["category"], 0) + 1
    return render_template(
        "restaurant/menu.html",
        page_title="Menu",
        body_class="owner-page",
        restaurant=restaurant,
        categories=categories,
        dishes=dishes,
        dish_counts=dish_counts,
        nav_active="menu",
    )


def _dish_form_values(form) -> dict:
    selling_type = form.get("selling_type", "full")
    if selling_type not in ("full", "half", "both"):
        selling_type = "full"
    values = {
        "name": (form.get("name") or "").strip(),
        "description": (form.get("description") or "").strip(),
        "category": (form.get("category") or "").strip(),
        "is_veg": 1 if form.get("is_veg") == "1" else 0,
        "selling_type": selling_type,
        "price_full": form.get("price_full", type=int),
        "price_half": form.get("price_half", type=int),
        "is_available": 1 if form.get("is_available", "1") == "1" else 0,
        "is_recommended": 1 if form.get("is_recommended") == "1" else 0,
        "image_url": (form.get("image_url") or "").strip(),
    }
    return values


def _validate_dish(values, categories) -> list[str]:
    errors = []
    if len(values["name"]) < 2:
        errors.append("Give the dish a name.")
    if values["category"] not in {c["name"] for c in categories}:
        errors.append("Pick a menu category.")
    if values["selling_type"] in ("full", "both") and not values["price_full"]:
        errors.append("Add a Full price.")
    if values["selling_type"] in ("half", "both") and not values["price_half"]:
        errors.append("Add a Half price.")
    for key in ("price_full", "price_half"):
        if values[key] is not None and values[key] <= 0:
            errors.append("Prices need to be more than ₹0.")
            break
    return errors


def _resolve_dish_prices(values):
    """Return (price_full, price_half) for the chosen selling type."""
    selling = values["selling_type"]
    if selling == "full":
        return values["price_full"], None
    if selling == "half":
        return values["price_half"], values["price_half"]
    return values["price_full"], values["price_half"]


@bp.route("/menu/add", methods=("GET", "POST"))
@owner_required
def add_dish():
    restaurant = _restaurant()
    categories = get_db().execute(
        "SELECT * FROM menu_categories WHERE restaurant_id = ? ORDER BY sort_order, name",
        (restaurant["id"],),
    ).fetchall()
    values = {
        "name": "", "description": "", "category": categories[0]["name"] if categories else "Recommended",
        "is_veg": 1, "selling_type": "full", "price_full": None, "price_half": None,
        "is_available": 1, "is_recommended": 1, "image_url": "",
    }
    if request.method == "POST":
        values = _dish_form_values(request.form)
        errors = _validate_dish(values, categories)
        if errors:
            for message in errors:
                flash(message, "error")
        else:
            uploaded = save_upload(request.files.get("image_file"), "dish")
            image = uploaded or values["image_url"] or image_for_dish(values["name"])
            price_full, price_half = _resolve_dish_prices(values)
            db = get_db()
            db.execute(
                """INSERT INTO dishes
                    (restaurant_id, name, description, category, is_veg, image,
                     price_full, price_half, selling_type, is_available, is_recommended)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (restaurant["id"], values["name"], values["description"], values["category"],
                 values["is_veg"], image, price_full, price_half, values["selling_type"],
                 values["is_available"], values["is_recommended"]),
            )
            db.commit()
            flash(f"{values['name']} is now on the menu. 🍽️", "success")
            return redirect(url_for("owner.menu"))
    return render_template(
        "restaurant/dish_form.html",
        page_title="Add a dish",
        body_class="owner-page",
        restaurant=restaurant,
        categories=categories,
        dish=None,
        values=values,
        nav_active="menu",
    )


@bp.route("/menu/<int:dish_id>/edit", methods=("GET", "POST"))
@owner_required
def edit_dish(dish_id: int):
    restaurant = _restaurant()
    db = get_db()
    dish = db.execute(
        "SELECT * FROM dishes WHERE id = ? AND restaurant_id = ?", (dish_id, restaurant["id"])
    ).fetchone()
    if not dish:
        abort(404)
    categories = db.execute(
        "SELECT * FROM menu_categories WHERE restaurant_id = ? ORDER BY sort_order, name",
        (restaurant["id"],),
    ).fetchall()
    values = {
        "name": dish["name"], "description": dish["description"], "category": dish["category"],
        "is_veg": dish["is_veg"], "selling_type": dish["selling_type"],
        "price_full": dish["price_full"], "price_half": dish["price_half"],
        "is_available": dish["is_available"], "is_recommended": dish["is_recommended"],
        "image_url": dish["image"] if dish["image"].startswith("http") else "",
    }
    if request.method == "POST":
        values = _dish_form_values(request.form)
        errors = _validate_dish(values, categories)
        if errors:
            for message in errors:
                flash(message, "error")
        else:
            uploaded = save_upload(request.files.get("image_file"), "dish")
            image = uploaded or values["image_url"] or dish["image"] or image_for_dish(values["name"])
            price_full, price_half = _resolve_dish_prices(values)
            db.execute(
                """UPDATE dishes SET name = ?, description = ?, category = ?, is_veg = ?,
                   image = ?, price_full = ?, price_half = ?, selling_type = ?,
                   is_available = ?, is_recommended = ? WHERE id = ?""",
                (values["name"], values["description"], values["category"], values["is_veg"],
                 image, price_full, price_half, values["selling_type"], values["is_available"],
                 values["is_recommended"], dish_id),
            )
            db.commit()
            flash(f"{values['name']} updated. ✏️", "success")
            return redirect(url_for("owner.menu"))
    return render_template(
        "restaurant/dish_form.html",
        page_title=f"Edit {dish['name']}",
        body_class="owner-page",
        restaurant=restaurant,
        categories=categories,
        dish=dish,
        values=values,
        nav_active="menu",
    )


@bp.post("/menu/<int:dish_id>/price")
@owner_required
def update_price(dish_id: int):
    restaurant = _restaurant()
    db = get_db()
    dish = db.execute(
        "SELECT * FROM dishes WHERE id = ? AND restaurant_id = ?", (dish_id, restaurant["id"])
    ).fetchone()
    if not dish:
        abort(404)
    price_full = request.form.get("price_full", type=int)
    price_half = request.form.get("price_half", type=int)
    if dish["selling_type"] in ("full", "both") and (not price_full or price_full <= 0):
        flash("Full price needs to be more than ₹0.", "error")
        return redirect(url_for("owner.menu"))
    if dish["selling_type"] in ("half", "both") and (not price_half or price_half <= 0):
        flash("Half price needs to be more than ₹0.", "error")
        return redirect(url_for("owner.menu"))
    if dish["selling_type"] == "full":
        db.execute("UPDATE dishes SET price_full = ? WHERE id = ?", (price_full, dish_id))
    elif dish["selling_type"] == "half":
        db.execute("UPDATE dishes SET price_full = ?, price_half = ? WHERE id = ?", (price_half, price_half, dish_id))
    else:
        db.execute("UPDATE dishes SET price_full = ?, price_half = ? WHERE id = ?", (price_full, price_half, dish_id))
    db.commit()
    flash(f"Prices for {dish['name']} updated.", "success")
    return redirect(url_for("owner.menu"))


@bp.post("/menu/<int:dish_id>/toggle-stock")
@owner_required
def toggle_stock(dish_id: int):
    restaurant = _restaurant()
    db = get_db()
    dish = db.execute(
        "SELECT * FROM dishes WHERE id = ? AND restaurant_id = ?", (dish_id, restaurant["id"])
    ).fetchone()
    if not dish:
        abort(404)
    new_state = 0 if dish["is_available"] else 1
    db.execute("UPDATE dishes SET is_available = ? WHERE id = ?", (new_state, dish_id))
    db.commit()
    flash(
        f"{dish['name']} is available again." if new_state else f"{dish['name']} marked out of stock.",
        "success",
    )
    return redirect(url_for("owner.menu"))


@bp.post("/menu/<int:dish_id>/delete")
@owner_required
def delete_dish(dish_id: int):
    restaurant = _restaurant()
    db = get_db()
    dish = db.execute(
        "SELECT * FROM dishes WHERE id = ? AND restaurant_id = ?", (dish_id, restaurant["id"])
    ).fetchone()
    if not dish:
        abort(404)
    db.execute("DELETE FROM dishes WHERE id = ?", (dish_id,))
    db.commit()
    flash(f"{dish['name']} removed from the menu.", "info")
    return redirect(url_for("owner.menu"))


@bp.post("/categories/add")
@owner_required
def add_category():
    restaurant = _restaurant()
    name = (request.form.get("name") or "").strip()
    db = get_db()
    if not name:
        flash("Give the category a name.", "error")
        return redirect(url_for("owner.menu"))
    existing = db.execute(
        "SELECT 1 FROM menu_categories WHERE restaurant_id = ? AND name = ?",
        (restaurant["id"], name),
    ).fetchone()
    if existing:
        flash("That category already exists.", "error")
        return redirect(url_for("owner.menu"))
    max_sort = db.execute(
        "SELECT COALESCE(MAX(sort_order), 0) AS n FROM menu_categories WHERE restaurant_id = ?",
        (restaurant["id"],),
    ).fetchone()["n"]
    db.execute(
        "INSERT INTO menu_categories (restaurant_id, name, sort_order) VALUES (?, ?, ?)",
        (restaurant["id"], name, max_sort + 1),
    )
    db.commit()
    flash(f"Category '{name}' added.", "success")
    return redirect(url_for("owner.menu"))


@bp.post("/categories/<int:category_id>/rename")
@owner_required
def rename_category(category_id: int):
    restaurant = _restaurant()
    db = get_db()
    category = db.execute(
        "SELECT * FROM menu_categories WHERE id = ? AND restaurant_id = ?",
        (category_id, restaurant["id"]),
    ).fetchone()
    if not category:
        abort(404)
    new_name = (request.form.get("name") or "").strip()
    if not new_name:
        flash("The category needs a name.", "error")
        return redirect(url_for("owner.menu"))
    clash = db.execute(
        "SELECT 1 FROM menu_categories WHERE restaurant_id = ? AND name = ? AND id != ?",
        (restaurant["id"], new_name, category_id),
    ).fetchone()
    if clash:
        flash("Another category already uses that name.", "error")
        return redirect(url_for("owner.menu"))
    db.execute("UPDATE menu_categories SET name = ? WHERE id = ?", (new_name, category_id))
    db.execute(
        "UPDATE dishes SET category = ? WHERE restaurant_id = ? AND category = ?",
        (new_name, restaurant["id"], category["name"]),
    )
    db.commit()
    flash("Category renamed.", "success")
    return redirect(url_for("owner.menu"))


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------


@bp.route("/orders")
@owner_required
def orders():
    restaurant = _restaurant()
    db = get_db()
    status_filter = request.args.get("status", "active")
    where = ["o.restaurant_id = ?"]
    params = [restaurant["id"]]
    if status_filter == "active":
        where.append("o.status IN ('placed', 'accepted', 'preparing', 'out_for_delivery')")
    elif status_filter in ("delivered", "cancelled"):
        where.append("o.status = ?")
        params.append(status_filter)
    rows = db.execute(
        f"""SELECT o.*, u.name AS customer_name, u.mobile AS customer_mobile
            FROM orders o JOIN users u ON u.id = o.user_id
            WHERE {' AND '.join(where)}
            ORDER BY
               CASE o.status WHEN 'placed' THEN 0 WHEN 'accepted' THEN 1
                    WHEN 'preparing' THEN 2 WHEN 'out_for_delivery' THEN 3 ELSE 4 END,
               o.created_at DESC""",
        params,
    ).fetchall()
    counts = {
        "active": db.execute(
            """SELECT COUNT(*) AS n FROM orders WHERE restaurant_id = ?
               AND status IN ('placed','accepted','preparing','out_for_delivery')""",
            (restaurant["id"],),
        ).fetchone()["n"],
        "delivered": db.execute(
            "SELECT COUNT(*) AS n FROM orders WHERE restaurant_id = ? AND status = 'delivered'",
            (restaurant["id"],),
        ).fetchone()["n"],
        "cancelled": db.execute(
            "SELECT COUNT(*) AS n FROM orders WHERE restaurant_id = ? AND status = 'cancelled'",
            (restaurant["id"],),
        ).fetchone()["n"],
    }
    return render_template(
        "restaurant/orders.html",
        page_title="Orders",
        body_class="owner-page",
        restaurant=restaurant,
        orders=_attach_items(rows),
        filter=status_filter,
        counts=counts,
        nav_active="orders",
    )


@bp.post("/orders/<int:order_id>/status")
@owner_required
def update_order_status(order_id: int):
    restaurant = _restaurant()
    db = get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id = ? AND restaurant_id = ?",
        (order_id, restaurant["id"]),
    ).fetchone()
    if not order:
        abort(404)
    target = request.form.get("status") or ""
    allowed = {status for status, _ in ACTION_MAP.get(order["status"], [])}
    if target not in allowed:
        flash("That status change isn't possible from here.", "error")
        return redirect(url_for("owner.orders"))
    if target == "cancelled":
        payment_status = "refunded" if order["payment_status"] == "paid" else order["payment_status"]
        db.execute(
            "UPDATE orders SET status = 'cancelled', payment_status = ?, auto_track = 0, updated_at = ? WHERE id = ?",
            (payment_status, now_str(), order_id),
        )
    elif target == "delivered":
        db.execute(
            "UPDATE orders SET status = 'delivered', auto_track = 0, updated_at = ?, delivered_at = ? WHERE id = ?",
            (now_str(), now_str(), order_id),
        )
    else:
        db.execute(
            "UPDATE orders SET status = ?, auto_track = 0, updated_at = ? WHERE id = ?",
            (target, now_str(), order_id),
        )
    log_order_event(db, order_id, target, STATUS_NOTES[target])
    db.commit()
    flash(f"Order {order_id} moved to {STATUS_LABELS.get(target, target)}. ✅", "success")
    return redirect(safe_next(request.form.get("next"), url_for("owner.orders")))


# ---------------------------------------------------------------------------
# Reviews + insights
# ---------------------------------------------------------------------------


@bp.route("/reviews")
@owner_required
def reviews():
    restaurant = _restaurant()
    db = get_db()
    rows = db.execute(
        """SELECT rev.*, u.name AS user_name FROM reviews rev
           JOIN users u ON u.id = rev.user_id
           WHERE rev.restaurant_id = ? ORDER BY rev.created_at DESC""",
        (restaurant["id"],),
    ).fetchall()
    summary = db.execute(
        """SELECT COUNT(*) AS n, COALESCE(AVG(rating), 0) AS avg
           FROM reviews WHERE restaurant_id = ?""",
        (restaurant["id"],),
    ).fetchone()
    breakdown = {row["rating"]: row["n"] for row in db.execute(
        "SELECT rating, COUNT(*) AS n FROM reviews WHERE restaurant_id = ? GROUP BY rating",
        (restaurant["id"],),
    ).fetchall()}
    return render_template(
        "restaurant/reviews.html",
        page_title="Reviews",
        body_class="owner-page",
        restaurant=restaurant,
        reviews=rows,
        review_count=summary["n"],
        review_avg=round(summary["avg"], 1) if summary["n"] else 0,
        breakdown=breakdown,
        nav_active="reviews",
    )


@bp.route("/analytics")
@owner_required
def analytics():
    restaurant = _restaurant()
    db = get_db()
    today = datetime.now().date()
    labels = []
    orders_by_day = []
    revenue_by_day = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        day_str = day.strftime("%Y-%m-%d")
        labels.append(day.strftime("%a"))
        row = db.execute(
            """SELECT COUNT(*) AS n, COALESCE(SUM(grand_total), 0) AS revenue
               FROM orders WHERE restaurant_id = ? AND date(created_at) = ?
                 AND status != 'cancelled'""",
            (restaurant["id"], day_str),
        ).fetchone()
        orders_by_day.append(row["n"])
        revenue_by_day.append(row["revenue"])

    top_dishes = db.execute(
        """SELECT oi.name, SUM(oi.quantity) AS qty, SUM(oi.quantity * oi.unit_price) AS revenue
           FROM order_items oi JOIN orders o ON o.id = oi.order_id
           WHERE o.restaurant_id = ? AND o.status != 'cancelled'
           GROUP BY oi.name ORDER BY qty DESC LIMIT 8""",
        (restaurant["id"],),
    ).fetchall()
    week = db.execute(
        """SELECT COUNT(*) AS n, COALESCE(SUM(grand_total), 0) AS revenue
           FROM orders WHERE restaurant_id = ? AND status != 'cancelled'
             AND date(created_at) >= date('now', 'localtime', '-6 days')""",
        (restaurant["id"],),
    ).fetchone()
    delivered = db.execute(
        """SELECT COUNT(*) AS n FROM orders WHERE restaurant_id = ? AND status = 'delivered'
           AND date(created_at) >= date('now', 'localtime', '-6 days')""",
        (restaurant["id"],),
    ).fetchone()["n"]
    return render_template(
        "restaurant/analytics.html",
        page_title="Insights",
        body_class="owner-page",
        restaurant=restaurant,
        start_date=(today - timedelta(days=6)).strftime("%Y-%m-%d %H:%M:%S"),
        labels=labels,
        orders_by_day=orders_by_day,
        revenue_by_day=revenue_by_day,
        top_dishes=top_dishes,
        week_orders=week["n"],
        week_revenue=week["revenue"],
        week_delivered=delivered,
        aov=round(week["revenue"] / week["n"]) if week["n"] else 0,
        nav_active="analytics",
    )


# ---------------------------------------------------------------------------
# Restaurant profile
# ---------------------------------------------------------------------------


@bp.route("/profile", methods=("GET", "POST"))
@owner_required
def profile():
    restaurant = _restaurant()
    if request.method == "POST":
        form = request.form
        name = (form.get("name") or "").strip()
        cuisines = (form.get("cuisines") or "").strip()
        description = (form.get("description") or "").strip()
        address = (form.get("address") or "").strip()
        area = (form.get("area") or "").strip()
        city = (form.get("city") or "Bengaluru").strip()
        opening_time = (form.get("opening_time") or "").strip()
        closing_time = (form.get("closing_time") or "").strip()
        veg_type = form.get("veg_type") or "both"
        offer = (form.get("offer") or "").strip()
        image_url = (form.get("image_url") or "").strip()
        image_choice = form.get("image_choice") or ""

        errors = []
        if len(name) < 3:
            errors.append("Restaurant name needs at least 3 characters.")
        if not cuisines:
            errors.append("Add at least one cuisine.")
        if not address:
            errors.append("Add the restaurant address.")
        if not area:
            errors.append("Add the area.")
        if not TIME_RE.match(opening_time) or not TIME_RE.match(closing_time):
            errors.append("Use 24-hour times like 10:00 and 23:00.")
        if veg_type not in ("veg", "nonveg", "both"):
            errors.append("Choose veg, non-veg or both.")

        if errors:
            for message in errors:
                flash(message, "error")
        else:
            uploaded = save_upload(request.files.get("image_file"), "restaurant")
            image = restaurant["image"]
            if uploaded:
                image = uploaded
            elif image_url:
                image = image_url
            elif image_choice in {name for name, _ in DEFAULT_RESTAURANT_IMAGES}:
                image = url_for("static", filename=f"images/{image_choice}")
            db = get_db()
            db.execute(
                """UPDATE restaurants SET name = ?, cuisines = ?, description = ?, address = ?,
                   area = ?, city = ?, opening_time = ?, closing_time = ?, veg_type = ?,
                   offer = ?, image = ? WHERE id = ?""",
                (name, cuisines, description, address, area, city, opening_time, closing_time,
                 veg_type, offer, image, restaurant["id"]),
            )
            db.commit()
            flash("Restaurant profile updated. 🏪", "success")
            return redirect(url_for("owner.profile"))

    return render_template(
        "restaurant/profile.html",
        page_title="Restaurant profile",
        body_class="owner-page",
        restaurant=restaurant,
        default_images=DEFAULT_RESTAURANT_IMAGES,
        areas=BENGALURU_AREAS,
        nav_active="profile",
    )


@bp.post("/account")
@owner_required
def update_account():
    form = request.form
    name = (form.get("name") or "").strip()
    email = (form.get("email") or "").strip().lower()
    mobile = (form.get("mobile") or "").strip()
    db = get_db()
    errors = []
    if len(name) < 2:
        errors.append("Owner name needs at least 2 characters.")
    if "@" not in email or "." not in email:
        errors.append("Enter a valid email address.")
    if not (mobile.isdigit() and len(mobile) == 10 and mobile[0] in "6789"):
        errors.append("Mobile number should be 10 digits and start with 6-9.")
    if not errors:
        clash = db.execute(
            "SELECT 1 FROM users WHERE (email = ? OR mobile = ?) AND id != ?",
            (email, mobile, g.user["id"]),
        ).fetchone()
        if clash:
            errors.append("That email or mobile number belongs to another account.")
    if errors:
        for message in errors:
            flash(message, "error")
    else:
        db.execute(
            "UPDATE users SET name = ?, email = ?, mobile = ? WHERE id = ?",
            (name, email, mobile, g.user["id"]),
        )
        db.commit()
        flash("Owner account details updated.", "success")
    return redirect(url_for("owner.profile"))
