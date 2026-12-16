"""Customer-facing browsing, profile and address management."""

from __future__ import annotations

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
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db
from utils import (
    BENGALURU_AREAS,
    FOOD_CATEGORIES,
    customer_required,
    get_cart_state,
    is_valid_email,
    is_valid_mobile,
    is_valid_pincode,
    now_str,
    safe_next,
)

bp = Blueprint("customer", __name__)

# The round category rail on the home page.  The third value is what we
# search for in restaurant cuisines.
CATEGORY_RAIL = [
    ("Biryani", "🍛", "Biryani"),
    ("Pizza", "🍕", "Pizza"),
    ("Burgers", "🍔", "Burgers"),
    ("South Indian", "🥘", "South Indian"),
    ("North Indian", "🍲", "North Indian"),
    ("Chinese", "🥡", "Chinese"),
    ("Desserts", "🍰", "Desserts"),
    ("Cafes", "☕", "Cafe"),
    ("Rolls", "🌯", "Rolls"),
    ("Thali", "🍽️", "Thali"),
    ("Healthy", "🥗", "Healthy"),
    ("Beverages", "🥤", "Beverages"),
]

PRICE_BUCKETS = {
    "under-300": (0, 300),
    "300-500": (300, 500),
    "500-800": (500, 800),
    "above-800": (800, 100000),
}

SORTS = {
    "relevance": "r.is_open DESC, r.rating DESC, r.delivery_time ASC",
    "rating": "r.rating DESC, r.rating_count DESC",
    "delivery": "r.delivery_time ASC, r.rating DESC",
    "cost_low": "r.price_for_two ASC, r.rating DESC",
    "cost_high": "r.price_for_two DESC, r.rating DESC",
}


def _favorite_ids() -> set:
    return g.get("favorite_ids", set())


@bp.route("/")
def home():
    db = get_db()
    all_restaurants = [dict(row) for row in db.execute("SELECT * FROM restaurants").fetchall()]
    area = (request.args.get("area") or "").strip()
    if area and area != "All areas":
        visible = [r for r in all_restaurants if r["area"] == area]
    else:
        visible = all_restaurants

    top_rated = sorted(visible, key=lambda r: r["rating"], reverse=True)[:8]
    fast = sorted([r for r in visible if r["delivery_time"] <= 32], key=lambda r: r["delivery_time"])[:8]
    pure_veg = sorted([r for r in visible if r["veg_type"] == "veg"], key=lambda r: r["rating"], reverse=True)[:8]
    offers = sorted([r for r in visible if r["offer"].strip()], key=lambda r: r["rating"], reverse=True)[:8]

    hero_image = url_for("static", filename="images/hero-bowl.svg")
    cuisines = sorted({part.strip() for r in all_restaurants for part in r["cuisines"].split(",")})
    return render_template(
        "customer/home.html",
        page_title="Order food online",
        body_class="home-page",
        categories=CATEGORY_RAIL,
        areas=BENGALURU_AREAS,
        selected_area=area or "All areas",
        top_rated=top_rated,
        fast_delivery=fast,
        pure_veg=pure_veg,
        offers=offers,
        hero_image=hero_image,
        total_restaurants=len(all_restaurants),
        cuisine_count=len(cuisines),
        favorites=_favorite_ids(),
    )


@bp.route("/restaurants")
def restaurants():
    db = get_db()
    q = (request.args.get("q") or "").strip()
    area = (request.args.get("area") or "").strip()
    veg = request.args.get("veg") == "1"
    rating = request.args.get("rating") or ""
    delivery = request.args.get("delivery") or ""
    price = request.args.get("price") or ""
    cuisine = (request.args.get("cuisine") or "").strip()
    offers = request.args.get("offers") == "1"
    sort = request.args.get("sort") or "relevance"

    where = ["1 = 1"]
    params: list = []

    if q:
        like = f"%{q}%"
        where.append(
            """(r.name LIKE ? OR r.cuisines LIKE ? OR r.description LIKE ?
                OR EXISTS (SELECT 1 FROM dishes d WHERE d.restaurant_id = r.id AND d.name LIKE ?))"""
        )
        params.extend([like, like, like, like])
    if area:
        where.append("r.area = ?")
        params.append(area)
    if veg:
        where.append("r.veg_type = 'veg'")
    if rating in ("4.0", "4.5"):
        where.append("r.rating >= ?")
        params.append(float(rating))
    if delivery in ("20", "30", "45"):
        where.append("r.delivery_time <= ?")
        params.append(int(delivery))
    if price in PRICE_BUCKETS:
        low, high = PRICE_BUCKETS[price]
        where.append("r.price_for_two >= ? AND r.price_for_two < ?")
        params.extend([low, high])
    if cuisine:
        where.append("r.cuisines LIKE ?")
        params.append(f"%{cuisine}%")
    if offers:
        where.append("TRIM(r.offer) != ''")

    order_by = SORTS.get(sort, SORTS["relevance"])
    sql = f"SELECT r.* FROM restaurants r WHERE {' AND '.join(where)} ORDER BY {order_by}"
    results = [dict(row) for row in db.execute(sql, params).fetchall()]

    cuisine_rows = db.execute("SELECT cuisines FROM restaurants").fetchall()
    cuisines = sorted({part.strip() for row in cuisine_rows for part in row["cuisines"].split(",")})

    active_filters = {
        "q": q,
        "area": area,
        "veg": veg,
        "rating": rating,
        "delivery": delivery,
        "price": price,
        "cuisine": cuisine,
        "offers": offers,
        "sort": sort if sort in SORTS else "relevance",
    }
    filter_count = sum(
        1 for key in ("veg", "rating", "delivery", "price", "cuisine", "offers", "area") if active_filters[key]
    )
    return render_template(
        "customer/restaurants.html",
        page_title=("Search results" if q else "Restaurants"),
        body_class="listing-page",
        results=results,
        restaurants=results,
        cuisines=cuisines,
        areas=BENGALURU_AREAS,
        filters=active_filters,
        filter_count=filter_count,
        favorites=_favorite_ids(),
        result_count=len(results),
    )


@bp.route("/restaurant/<int:restaurant_id>")
def restaurant_detail(restaurant_id: int):
    db = get_db()
    restaurant = db.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
    if not restaurant:
        abort(404)

    categories = db.execute(
        "SELECT * FROM menu_categories WHERE restaurant_id = ? ORDER BY sort_order, name",
        (restaurant_id,),
    ).fetchall()
    dishes = [dict(row) for row in db.execute(
        "SELECT * FROM dishes WHERE restaurant_id = ? ORDER BY category, name", (restaurant_id,)
    ).fetchall()]

    sections = []
    seen_categories = set()
    for category in categories:
        category_dishes = [dish for dish in dishes if dish["category"] == category["name"]]
        seen_categories.add(category["name"])
        if category_dishes:
            sections.append({"name": category["name"], "dishes": category_dishes})
    leftovers = [dish for dish in dishes if dish["category"] not in seen_categories]
    if leftovers:
        sections.append({"name": "More from the kitchen", "dishes": leftovers})

    reviews = db.execute(
        """SELECT rev.*, u.name AS user_name FROM reviews rev
           JOIN users u ON u.id = rev.user_id
           WHERE rev.restaurant_id = ?
           ORDER BY rev.created_at DESC LIMIT 30""",
        (restaurant_id,),
    ).fetchall()
    rating_summary = db.execute(
        "SELECT COUNT(*) AS n, COALESCE(AVG(rating), 0) AS avg FROM reviews WHERE restaurant_id = ?",
        (restaurant_id,),
    ).fetchone()
    rating_breakdown = db.execute(
        "SELECT rating, COUNT(*) AS n FROM reviews WHERE restaurant_id = ? GROUP BY rating",
        (restaurant_id,),
    ).fetchall()

    cart_payload = []
    if g.user and g.user["role"] == "customer":
        state = get_cart_state(g.user["id"])
        if state and state["restaurant"] and state["restaurant"]["id"] == restaurant_id:
            cart_payload = [
                {
                    "id": item["cart_item_id"],
                    "dish_id": item["dish_id"],
                    "portion": item["portion"],
                    "quantity": item["quantity"],
                }
                for item in state["items"]
            ]

    return render_template(
        "customer/restaurant.html",
        page_title=restaurant["name"],
        body_class="restaurant-page",
        restaurant=restaurant,
        sections=sections,
        dishes=dishes,
        reviews=reviews,
        review_count=rating_summary["n"],
        review_avg=round(rating_summary["avg"], 1) if rating_summary["n"] else None,
        rating_breakdown={row["rating"]: row["n"] for row in rating_breakdown},
        is_favorite=restaurant_id in _favorite_ids(),
        cart_payload=cart_payload,
        menu_dish_count=len(dishes),
    )


@bp.route("/favorites")
@customer_required
def favorites():
    rows = get_db().execute(
        """SELECT r.* FROM favorites f JOIN restaurants r ON r.id = f.restaurant_id
           WHERE f.user_id = ? ORDER BY f.created_at DESC""",
        (g.user["id"],),
    ).fetchall()
    return render_template(
        "customer/favorites.html",
        page_title="Your favourites",
        body_class="favorites-page",
        restaurants=[dict(row) for row in rows],
        favorites=_favorite_ids(),
    )


@bp.route("/profile")
@customer_required
def profile():
    db = get_db()
    addresses = db.execute(
        "SELECT * FROM addresses WHERE user_id = ? ORDER BY is_default DESC, id", (g.user["id"],)
    ).fetchall()
    order_count = db.execute(
        "SELECT COUNT(*) AS n FROM orders WHERE user_id = ?", (g.user["id"],)
    ).fetchone()["n"]
    favorite_count = db.execute(
        "SELECT COUNT(*) AS n FROM favorites WHERE user_id = ?", (g.user["id"],)
    ).fetchone()["n"]
    return render_template(
        "customer/profile.html",
        page_title="Your profile",
        body_class="profile-page",
        addresses=addresses,
        order_count=order_count,
        favorite_count=favorite_count,
        areas=BENGALURU_AREAS,
    )


@bp.post("/profile/update")
@customer_required
def update_profile():
    form = request.form
    name = (form.get("name") or "").strip()
    email = (form.get("email") or "").strip().lower()
    mobile = (form.get("mobile") or "").strip()
    errors = []
    if len(name) < 2:
        errors.append("Name needs at least 2 characters.")
    if not is_valid_email(email):
        errors.append("That email doesn't look right.")
    if not is_valid_mobile(mobile):
        errors.append("Mobile number should be 10 digits and start with 6, 7, 8 or 9.")
    db = get_db()
    if not errors:
        clash = db.execute(
            "SELECT id FROM users WHERE (email = ? OR mobile = ?) AND id != ?",
            (email, mobile, g.user["id"]),
        ).fetchone()
        if clash:
            errors.append("That email or mobile number is already used by another account.")
    if errors:
        for message in errors:
            flash(message, "error")
    else:
        db.execute(
            "UPDATE users SET name = ?, email = ?, mobile = ? WHERE id = ?",
            (name, email, mobile, g.user["id"]),
        )
        db.commit()
        flash("Profile updated. Looking good! ✨", "success")
    return redirect(url_for("customer.profile"))


@bp.post("/profile/password")
@customer_required
def update_password():
    current = request.form.get("current_password") or ""
    new = request.form.get("new_password") or ""
    confirm = request.form.get("confirm_password") or ""
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (g.user["id"],)).fetchone()
    if not check_password_hash(user["password_hash"], current):
        flash("Your current password doesn't match.", "error")
    elif len(new) < 6:
        flash("New password needs at least 6 characters.", "error")
    elif new != confirm:
        flash("New passwords don't match.", "error")
    else:
        db.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (generate_password_hash(new), g.user["id"]),
        )
        db.commit()
        flash("Password changed successfully. 🔐", "success")
    return redirect(url_for("customer.profile"))


# ---------------------------------------------------------------------------
# Addresses
# ---------------------------------------------------------------------------


def _validate_address(form) -> tuple[dict, list[str]]:
    data = {
        "label": (form.get("label") or "Home").strip().title(),
        "house": (form.get("house") or "").strip(),
        "street": (form.get("street") or "").strip(),
        "area": (form.get("area") or "").strip(),
        "city": (form.get("city") or "Bengaluru").strip(),
        "pincode": (form.get("pincode") or "").strip(),
    }
    errors = []
    if data["label"] not in ("Home", "Work", "Other"):
        data["label"] = "Home"
    if not data["house"]:
        errors.append("Add a house or flat number.")
    if not data["street"]:
        errors.append("Add a street, building or society.")
    if not data["area"]:
        errors.append("Add the area.")
    if not data["city"]:
        errors.append("Add the city.")
    if not is_valid_pincode(data["pincode"]):
        errors.append("Pincode should be 6 digits.")
    return data, errors


def _redirect_after_address(form) -> str:
    fallback = url_for("customer.profile")
    return safe_next(form.get("next"), fallback)


@bp.post("/addresses/add")
@customer_required
def add_address():
    data, errors = _validate_address(request.form)
    if errors:
        for message in errors:
            flash(message, "error")
        return redirect(_redirect_after_address(request.form))

    db = get_db()
    existing = db.execute(
        "SELECT COUNT(*) AS n FROM addresses WHERE user_id = ?", (g.user["id"],)
    ).fetchone()["n"]
    make_default = request.form.get("is_default") == "1" or existing == 0
    if make_default:
        db.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (g.user["id"],))
    db.execute(
        """INSERT INTO addresses (user_id, label, house, street, area, city, pincode, is_default, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (g.user["id"], data["label"], data["house"], data["street"], data["area"],
         data["city"], data["pincode"], 1 if make_default else 0, now_str()),
    )
    db.commit()
    flash("New address saved. 📍", "success")
    return redirect(_redirect_after_address(request.form))


@bp.post("/addresses/<int:address_id>/update")
@customer_required
def update_address(address_id: int):
    db = get_db()
    address = db.execute(
        "SELECT * FROM addresses WHERE id = ? AND user_id = ?", (address_id, g.user["id"])
    ).fetchone()
    if not address:
        abort(404)
    data, errors = _validate_address(request.form)
    if errors:
        for message in errors:
            flash(message, "error")
        return redirect(url_for("customer.profile"))
    make_default = request.form.get("is_default") == "1"
    if make_default:
        db.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (g.user["id"],))
    db.execute(
        """UPDATE addresses SET label = ?, house = ?, street = ?, area = ?, city = ?,
           pincode = ?, is_default = ? WHERE id = ?""",
        (data["label"], data["house"], data["street"], data["area"], data["city"],
         data["pincode"], 1 if make_default or address["is_default"] else 0, address_id),
    )
    db.commit()
    flash("Address updated. 📍", "success")
    return redirect(url_for("customer.profile"))


@bp.post("/addresses/<int:address_id>/delete")
@customer_required
def delete_address(address_id: int):
    db = get_db()
    address = db.execute(
        "SELECT * FROM addresses WHERE id = ? AND user_id = ?", (address_id, g.user["id"])
    ).fetchone()
    if not address:
        abort(404)
    db.execute("DELETE FROM addresses WHERE id = ?", (address_id,))
    if address["is_default"]:
        replacement = db.execute(
            "SELECT id FROM addresses WHERE user_id = ? ORDER BY id LIMIT 1", (g.user["id"],)
        ).fetchone()
        if replacement:
            db.execute("UPDATE addresses SET is_default = 1 WHERE id = ?", (replacement["id"],))
    db.commit()
    flash("Address removed.", "info")
    return redirect(url_for("customer.profile"))


@bp.post("/addresses/<int:address_id>/default")
@customer_required
def default_address(address_id: int):
    db = get_db()
    address = db.execute(
        "SELECT id FROM addresses WHERE id = ? AND user_id = ?", (address_id, g.user["id"])
    ).fetchone()
    if not address:
        abort(404)
    db.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (g.user["id"],))
    db.execute("UPDATE addresses SET is_default = 1 WHERE id = ?", (address_id,))
    db.commit()
    flash("Default address updated.", "success")
    return redirect(url_for("customer.profile"))
