"""Shared helpers for Munchzy.

Everything in here is intentionally small and explicit so the routes stay
readable.  Cart math in particular lives here because both the JSON API
(cart drawer) and the classic form routes (cart page) need exactly the same
answers - there is no point in calculating a bill twice.
"""

from __future__ import annotations

import os
import re
import secrets
import uuid
from datetime import datetime, timedelta
from functools import wraps
from typing import Any

from flask import (
    abort,
    current_app,
    flash,
    g,
    redirect,
    request,
    session,
    url_for,
)

from database import get_db

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PLATFORM_FEE = 6
FREE_DELIVERY_ABOVE = 499
STANDARD_DELIVERY_FEE = 39
GST_RATE = 0.05

ORDER_FLOW = [
    ("placed", "Order placed"),
    ("accepted", "Accepted by restaurant"),
    ("preparing", "Preparing your food"),
    ("out_for_delivery", "Out for delivery"),
    ("delivered", "Delivered"),
]
ORDER_STEPS = [key for key, _ in ORDER_FLOW]
STATUS_LABELS = dict(ORDER_FLOW) | {"cancelled": "Cancelled"}

# Seconds it takes the demo order to move to the next stage *by itself*.
# A restaurant can take over at any point (auto_track is switched off when
# they touch the order).
AUTO_ADVANCE_SECONDS = {
    "placed": 25,
    "accepted": 40,
    "preparing": 65,
    "out_for_delivery": 90,
}

DELIVERY_PARTNERS = [
    ("Ravi Kumar", "+91 98450 11223"),
    ("Suresh Babu", "+91 99001 44556"),
    ("Imran Shaikh", "+91 97400 77889"),
    ("Deepak Yadav", "+91 90080 33445"),
    ("Manoj Pillai", "+91 98860 55667"),
]

BENGALURU_AREAS = [
    "Koramangala",
    "Indiranagar",
    "HSR Layout",
    "Jayanagar",
    "Whitefield",
    "MG Road",
    "Malleshwaram",
    "BTM Layout",
    "Marathahalli",
    "Rajajinagar",
    "Church Street",
    "Basavanagudi",
    "Frazer Town",
]

FOOD_CATEGORIES = [
    "Recommended",
    "Starters",
    "Main Course",
    "Breads",
    "Rice",
    "Desserts",
    "Beverages",
]

PAYMENT_METHODS = {
    "UPI": "UPI",
    "Card": "Credit / Debit Card",
    "Cash on Delivery": "Cash on Delivery",
}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$")
MOBILE_RE = re.compile(r"^[6-9]\d{9}$")
PINCODE_RE = re.compile(r"^\d{6}$")

# Local, hand-drawn fallback images (they are SVGs in static/images).
DEFAULT_RESTAURANT_IMAGES = [
    ("restaurant-default-1.svg", "Tomato kitchen"),
    ("restaurant-default-2.svg", "Saffron table"),
    ("restaurant-default-3.svg", "Green bowl"),
    ("restaurant-default-4.svg", "Purple plates"),
    ("restaurant-default-5.svg", "Warm bakery"),
    ("restaurant-default-6.svg", "Chilli street"),
]

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif", "svg"}


# ---------------------------------------------------------------------------
# Tiny value helpers
# ---------------------------------------------------------------------------


def now_str(offset_minutes: int = 0) -> str:
    """Local time in a SQLite-friendly format."""
    return (datetime.now() + timedelta(minutes=offset_minutes)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def order_code(order_or_id: Any) -> str:
    """MZ000042 - friendly, sortable order reference."""
    order_id = order_or_id["id"] if hasattr(order_or_id, "keys") else order_or_id
    return f"MZ{int(order_id):06d}"


def inr(value: Any) -> str:
    try:
        return f"₹{int(round(float(value))):,}"
    except (TypeError, ValueError):
        return "₹0"


def friendly_time(value: str | None) -> str:
    dt = parse_dt(value)
    if not dt:
        return ""
    today = datetime.now().date()
    delta = (today - dt.date()).days
    if delta == 0:
        return dt.strftime("Today, %I:%M %p").replace(" 0", " ")
    if delta == 1:
        return dt.strftime("Yesterday, %I:%M %p").replace(" 0", " ")
    if dt.year == today.year:
        return dt.strftime("%d %b, %I:%M %p").replace(" 0", " ")
    return dt.strftime("%d %b %Y, %I:%M %p").replace(" 0", " ")


def short_date(value: str | None) -> str:
    dt = parse_dt(value)
    return dt.strftime("%d %b %Y") if dt else ""


def clock_time(value: str | None) -> str:
    """Convert 24h 'HH:MM' strings to friendly '11:00 AM'."""
    if not value:
        return ""
    try:
        return datetime.strptime(value, "%H:%M").strftime("%I:%M %p").lstrip("0")
    except ValueError:
        return value


def initials(name: str | None) -> str:
    parts = [p for p in (name or "").strip().split() if p]
    return "".join(part[0] for part in parts[:2]).upper() or "M"


def is_valid_email(value: str) -> bool:
    return bool(EMAIL_RE.match((value or "").strip()))


def is_valid_mobile(value: str) -> bool:
    return bool(MOBILE_RE.match((value or "").strip()))


def is_valid_pincode(value: str) -> bool:
    return bool(PINCODE_RE.match((value or "").strip()))


def save_upload(file_storage, prefix: str = "image") -> str | None:
    """Save an uploaded image into static/uploads and return its web path."""
    if not file_storage or not getattr(file_storage, "filename", ""):
        return None
    ext = file_storage.filename.rsplit(".", 1)[-1].lower() if "." in file_storage.filename else ""
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return None
    filename = f"{prefix}-{uuid.uuid4().hex[:12]}.{ext}"
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)
    file_storage.save(os.path.join(upload_dir, filename))
    return url_for("static", filename=f"uploads/{filename}")


def safe_next(target: str | None, fallback: str) -> str:
    """Only allow local, relative redirect targets."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return fallback


# ---------------------------------------------------------------------------
# Access decorators
# ---------------------------------------------------------------------------


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.get("user"):
            flash("Please log in to continue.", "info")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped


def customer_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.get("user"):
            flash("Log in as a customer to continue.", "info")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        if g.user["role"] != "customer":
            flash("That page is for Munchzy customers. Here's your restaurant dashboard.", "info")
            return redirect(url_for("owner.dashboard"))
        return view(*args, **kwargs)

    return wrapped


def owner_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.get("user"):
            flash("Log in as a restaurant partner to continue.", "info")
            return redirect(url_for("auth.login", role="owner", next=request.full_path.rstrip("?")))
        if g.user["role"] != "owner":
            flash("That area is for restaurant partners. Hungry instead?", "info")
            return redirect(url_for("customer.home"))
        return view(*args, **kwargs)

    return wrapped


# ---------------------------------------------------------------------------
# CSRF
# ---------------------------------------------------------------------------


def csrf_token() -> str:
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(24)
    return session["_csrf"]


def validate_csrf() -> None:
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
        return
    token = request.form.get("_csrf") or request.headers.get("X-CSRF-Token")
    if not token or not secrets.compare_digest(str(token), str(session.get("_csrf", ""))):
        if request.path.startswith("/api/"):
            from flask import jsonify

            return jsonify(ok=False, error="Your session expired. Please refresh the page."), 400
        abort(400, description="Your session expired. Please go back, refresh and try again.")


# ---------------------------------------------------------------------------
# Cart + billing
# ---------------------------------------------------------------------------


class CartError(Exception):
    """A friendly cart problem (validation, conflict, closed restaurant...)."""

    def __init__(self, message: str, status: int = 400, data: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.data = data or {}


def delivery_fee_for(subtotal: int) -> int:
    return 0 if subtotal >= FREE_DELIVERY_ABOVE else STANDARD_DELIVERY_FEE


def get_coupon(code: str | None):
    if not code:
        return None
    return get_db().execute(
        "SELECT * FROM coupons WHERE code = ? AND is_active = 1", (code.strip().upper(),)
    ).fetchone()


def coupon_error(coupon, subtotal: int, delivery_fee: int, user_id: int | None) -> str | None:
    """Return a friendly reason the coupon can't be used, or None."""
    if not coupon:
        return "That coupon code doesn't exist."
    if subtotal < coupon["min_order"]:
        return f"Add a little more - this coupon needs a minimum order of {inr(coupon['min_order'])}."
    if coupon["first_order_only"]:
        db = get_db()
        previous = db.execute(
            "SELECT COUNT(*) AS n FROM orders WHERE user_id = ? AND status != 'cancelled'",
            (user_id,),
        ).fetchone()["n"]
        if previous:
            return "This coupon is only for your first Munchzy order."
    if coupon["discount_type"] == "delivery" and delivery_fee <= 0:
        return "Delivery is already free on this order, so this coupon won't add anything."
    return None


def coupon_discount(coupon, subtotal: int, delivery_fee: int) -> int:
    if not coupon:
        return 0
    if coupon["discount_type"] == "percent":
        value = round(subtotal * float(coupon["value"]) / 100)
        if coupon["max_discount"]:
            value = min(value, int(coupon["max_discount"]))
        return min(value, subtotal)
    if coupon["discount_type"] == "flat":
        return min(int(coupon["value"]), subtotal)
    if coupon["discount_type"] == "delivery":
        return min(int(coupon["value"]), delivery_fee)
    return 0


def make_bill(subtotal: int, delivery_fee: int, discount: int) -> dict:
    gst = round((subtotal - discount) * GST_RATE)
    grand_total = max(subtotal - discount, 0) + delivery_fee + gst + PLATFORM_FEE
    return {
        "item_total": subtotal,
        "delivery_fee": delivery_fee,
        "gst": gst,
        "platform_fee": PLATFORM_FEE,
        "discount": discount,
        "grand_total": grand_total,
        "free_delivery_above": FREE_DELIVERY_ABOVE,
        "free_delivery_gap": max(FREE_DELIVERY_ABOVE - subtotal, 0),
    }


def get_cart_row(user_id: int):
    return get_db().execute("SELECT * FROM carts WHERE user_id = ?", (user_id,)).fetchone()


def cart_count_for(user_id: int | None) -> int:
    if not user_id:
        return 0
    row = get_db().execute(
        """
        SELECT COALESCE(SUM(ci.quantity), 0) AS count
        FROM cart_items ci
        JOIN carts c ON c.id = ci.cart_id
        WHERE c.user_id = ?
        """,
        (user_id,),
    ).fetchone()
    return int(row["count"] or 0) if row else 0


def get_cart_state(user_id: int | None) -> dict | None:
    """Everything the cart drawer, cart page and checkout need."""
    if not user_id:
        return None
    db = get_db()
    cart = get_cart_row(user_id)
    if not cart:
        return None

    rows = db.execute(
        """
        SELECT ci.id AS cart_item_id, ci.quantity, ci.portion, ci.instructions,
               d.id AS dish_id, d.name, d.description, d.image, d.is_veg,
               d.price_full, d.price_half,
               r.id AS restaurant_id, r.name AS restaurant_name, r.is_open,
               r.delivery_time, r.image AS restaurant_image, r.area, r.city
        FROM cart_items ci
        JOIN dishes d ON d.id = ci.dish_id
        JOIN carts c ON c.id = ci.cart_id
        JOIN restaurants r ON r.id = c.restaurant_id
        WHERE ci.cart_id = ?
        ORDER BY ci.id
        """,
        (cart["id"],),
    ).fetchall()
    if not rows:
        return None

    items = []
    subtotal = 0
    for row in rows:
        unit_price = row["price_full"]
        if row["portion"] == "Half" and row["price_half"]:
            unit_price = row["price_half"]
        unit_price = int(unit_price or 0)
        line_total = unit_price * row["quantity"]
        subtotal += line_total
        items.append(
            {
                "cart_item_id": row["cart_item_id"],
                "dish_id": row["dish_id"],
                "name": row["name"],
                "description": row["description"],
                "image": row["image"],
                "is_veg": bool(row["is_veg"]),
                "portion": row["portion"],
                "unit_price": unit_price,
                "quantity": row["quantity"],
                "line_total": line_total,
                "instructions": row["instructions"] or "",
            }
        )

    restaurant = db.execute(
        "SELECT * FROM restaurants WHERE id = ?", (rows[0]["restaurant_id"],)
    ).fetchone()
    delivery_fee = delivery_fee_for(subtotal)
    coupon = get_coupon(cart["coupon_code"])
    error = coupon_error(coupon, subtotal, delivery_fee, user_id) if cart["coupon_code"] else None
    discount = coupon_discount(coupon, subtotal, delivery_fee) if coupon and not error else 0
    bill = make_bill(subtotal, delivery_fee, discount)
    return {
        "cart": cart,
        "restaurant": dict(restaurant) if restaurant else None,
        "items": items,
        "count": sum(item["quantity"] for item in items),
        "coupon": dict(coupon) if coupon else None,
        "coupon_code": cart["coupon_code"],
        "coupon_error": error,
        "bill": bill,
    }


def _dish_for_cart(dish_id: int):
    dish = get_db().execute(
        """
        SELECT d.*, r.name AS restaurant_name, r.is_open, r.delivery_time,
               r.image AS restaurant_image
        FROM dishes d JOIN restaurants r ON r.id = d.restaurant_id
        WHERE d.id = ?
        """,
        (dish_id,),
    ).fetchone()
    if not dish:
        raise CartError("That dish is no longer on the menu.")
    return dish


def add_to_cart(user_id: int, dish_id: int, portion: str, quantity: int, replace: bool = False) -> dict:
    db = get_db()
    quantity = max(1, min(int(quantity or 1), 20))
    dish = _dish_for_cart(dish_id)
    if not dish["is_available"]:
        raise CartError(f"Sorry, {dish['name']} is sold out right now.")
    if not dish["is_open"]:
        raise CartError(f"{dish['restaurant_name']} is closed right now. Try again when they're back.")

    # Normalise the portion against how the dish is sold.
    selling_type = dish["selling_type"]
    requested = (portion or "Full").title()
    if selling_type == "full":
        requested = "Full"
    elif selling_type == "half":
        requested = "Half"
    elif requested not in ("Half", "Full"):
        requested = "Full"
    if requested == "Half" and not dish["price_half"]:
        requested = "Full"

    cart = get_cart_row(user_id)
    existing_count = cart_count_for(user_id) if cart else 0
    if (
        cart
        and existing_count
        and cart["restaurant_id"] != dish["restaurant_id"]
        and not replace
    ):
        other = db.execute(
            "SELECT name FROM restaurants WHERE id = ?", (cart["restaurant_id"],)
        ).fetchone()
        raise CartError(
            "Your cart has items from another restaurant.",
            status=409,
            data={
                "conflict": True,
                "current_restaurant": other["name"] if other else "another restaurant",
                "new_restaurant": dish["restaurant_name"],
                "dish_id": dish["id"],
                "portion": requested,
                "quantity": quantity,
            },
        )

    if not cart:
        cur = db.execute(
            "INSERT INTO carts (user_id, restaurant_id, coupon_code, created_at, updated_at) VALUES (?, ?, NULL, ?, ?)",
            (user_id, dish["restaurant_id"], now_str(), now_str()),
        )
        cart_id = cur.lastrowid
    else:
        cart_id = cart["id"]
        if replace and cart["restaurant_id"] != dish["restaurant_id"]:
            db.execute("DELETE FROM cart_items WHERE cart_id = ?", (cart_id,))
            db.execute("UPDATE carts SET coupon_code = NULL WHERE id = ?", (cart_id,))
        db.execute(
            "UPDATE carts SET restaurant_id = ?, updated_at = ? WHERE id = ?",
            (dish["restaurant_id"], now_str(), cart_id),
        )

    db.execute(
        """
        INSERT INTO cart_items (cart_id, dish_id, portion, quantity, instructions)
        VALUES (?, ?, ?, ?, '')
        ON CONFLICT(cart_id, dish_id, portion)
        DO UPDATE SET quantity = MIN(cart_items.quantity + excluded.quantity, 20)
        """,
        (cart_id, dish["id"], requested, quantity),
    )
    db.commit()
    return get_cart_state(user_id)


def update_cart_item(user_id: int, item_id: int, quantity: int) -> dict | None:
    db = get_db()
    item = db.execute(
        """
        SELECT ci.* FROM cart_items ci JOIN carts c ON c.id = ci.cart_id
        WHERE ci.id = ? AND c.user_id = ?
        """,
        (item_id, user_id),
    ).fetchone()
    if not item:
        raise CartError("That cart item no longer exists.")
    if quantity <= 0:
        db.execute("DELETE FROM cart_items WHERE id = ?", (item_id,))
    else:
        db.execute(
            "UPDATE cart_items SET quantity = ? WHERE id = ?",
            (min(int(quantity), 20), item_id),
        )
    db.execute("UPDATE carts SET updated_at = ? WHERE id = ?", (now_str(), item["cart_id"]))
    db.execute(
        """
        DELETE FROM carts WHERE id = ?
          AND NOT EXISTS (SELECT 1 FROM cart_items WHERE cart_id = ?)
        """,
        (item["cart_id"], item["cart_id"]),
    )
    db.commit()
    return get_cart_state(user_id)


def remove_cart_item(user_id: int, item_id: int) -> dict | None:
    return update_cart_item(user_id, item_id, 0)


def set_item_instructions(user_id: int, item_id: int, instructions: str) -> dict | None:
    db = get_db()
    item = db.execute(
        """
        SELECT ci.* FROM cart_items ci JOIN carts c ON c.id = ci.cart_id
        WHERE ci.id = ? AND c.user_id = ?
        """,
        (item_id, user_id),
    ).fetchone()
    if not item:
        raise CartError("That cart item no longer exists.")
    db.execute(
        "UPDATE cart_items SET instructions = ? WHERE id = ?",
        ((instructions or "").strip()[:240], item_id),
    )
    db.commit()
    return get_cart_state(user_id)


def clear_cart(user_id: int) -> None:
    db = get_db()
    cart = get_cart_row(user_id)
    if cart:
        db.execute("DELETE FROM cart_items WHERE cart_id = ?", (cart["id"],))
        db.execute("DELETE FROM carts WHERE id = ?", (cart["id"],))
        db.commit()


def apply_coupon(user_id: int, code: str) -> dict:
    state = get_cart_state(user_id)
    if not state:
        raise CartError("Your cart is empty - add something delicious first.")
    db = get_db()
    code = (code or "").strip().upper()
    if not code:
        raise CartError("Enter a coupon code.")
    coupon = get_coupon(code)
    error = coupon_error(coupon, state["bill"]["item_total"], state["bill"]["delivery_fee"], user_id)
    if error:
        raise CartError(error)
    db.execute("UPDATE carts SET coupon_code = ?, updated_at = ? WHERE id = ?", (code, now_str(), state["cart"]["id"]))
    db.commit()
    return get_cart_state(user_id)


def remove_coupon(user_id: int) -> dict | None:
    db = get_db()
    cart = get_cart_row(user_id)
    if cart:
        db.execute("UPDATE carts SET coupon_code = NULL WHERE id = ?", (cart["id"],))
        db.commit()
    return get_cart_state(user_id)


# ---------------------------------------------------------------------------
# Orders and tracking
# ---------------------------------------------------------------------------


def log_order_event(db, order_id: int, status: str, note: str = "", when: str | None = None) -> None:
    db.execute(
        "INSERT INTO order_events (order_id, status, note, created_at) VALUES (?, ?, ?, ?)",
        (order_id, status, note, when or now_str()),
    )


def advance_order(order_id: int):
    """Move a demo order along when nobody from the restaurant has touched it.

    Real food delivery needs humans; for a portfolio demo we let orders glide
    through the stages so the tracker feels alive.  Any restaurant action
    flips auto_track off, which means owner updates always win.
    """
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not order or not order["auto_track"] or order["status"] in ("delivered", "cancelled"):
        return order
    label = STATUS_LABELS.get(order["status"])
    threshold = AUTO_ADVANCE_SECONDS.get(order["status"])
    updated = parse_dt(order["updated_at"])
    if not threshold or not updated:
        return order
    elapsed = (datetime.now() - updated).total_seconds()
    if elapsed < threshold:
        return order
    next_status = ORDER_STEPS[ORDER_STEPS.index(order["status"]) + 1]
    delivered_at = now_str() if next_status == "delivered" else order["delivered_at"]
    db.execute(
        "UPDATE orders SET status = ?, updated_at = ?, delivered_at = ? WHERE id = ?",
        (next_status, now_str(), delivered_at, order_id),
    )
    log_order_event(db, order_id, next_status, note=f"Auto update: {label} → {STATUS_LABELS[next_status]}")
    db.commit()
    return db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()


def get_order_for_user(order_id: int, user_id: int):
    return get_db().execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id)
    ).fetchone()


def order_events(order_id: int):
    return get_db().execute(
        "SELECT * FROM order_events WHERE order_id = ? ORDER BY id", (order_id,)
    ).fetchall()


def step_times(order_id: int) -> dict:
    events = order_events(order_id)
    times = {}
    for event in events:
        times[event["status"]] = event["created_at"]
    return times


def status_index(status: str) -> int:
    return ORDER_STEPS.index(status) if status in ORDER_STEPS else -1


def can_cancel_order(order) -> bool:
    return order["status"] in ("placed", "accepted")


def can_review_order(order, user_id: int) -> bool:
    if order["status"] != "delivered":
        return False
    db = get_db()
    existing = db.execute(
        "SELECT 1 FROM reviews WHERE order_id = ? AND user_id = ?", (order["id"], user_id)
    ).fetchone()
    return not existing


def order_totals_from_items(items) -> int:
    return sum(int(item["unit_price"]) * int(item["quantity"]) for item in items)
