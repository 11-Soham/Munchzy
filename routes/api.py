"""Small JSON API used by the cart drawer, live search and tracking poller."""

from __future__ import annotations

from functools import wraps

from flask import Blueprint, g, jsonify, request, url_for

from database import get_db
from utils import (
    STATUS_LABELS,
    CartError,
    add_to_cart,
    advance_order,
    apply_coupon,
    can_cancel_order,
    can_review_order,
    clear_cart,
    friendly_time,
    get_cart_state,
    order_code,
    order_events,
    remove_cart_item,
    remove_coupon,
    set_item_instructions,
    status_index,
    update_cart_item,
)

bp = Blueprint("api", __name__, url_prefix="/api")


def customer_api(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.get("user"):
            return jsonify(
                ok=False,
                error="Log in to use your cart.",
                login_url=url_for("auth.login", next=request.referrer or "/"),
            ), 401
        if g.user["role"] != "customer":
            return jsonify(
                ok=False,
                error="Restaurant accounts can't order. Log in as a customer to use the cart.",
            ), 403
        return view(*args, **kwargs)

    return wrapped


def serialize_cart(state) -> dict:
    if not state:
        return {
            "empty": True,
            "count": 0,
            "items": [],
            "restaurant": None,
            "bill": None,
            "coupon": None,
            "coupon_error": None,
            "cart_url": url_for("orders.cart"),
            "checkout_url": None,
        }
    restaurant = state["restaurant"]
    return {
        "empty": False,
        "count": state["count"],
        "restaurant": {
            "id": restaurant["id"],
            "name": restaurant["name"],
            "image": restaurant["image"],
            "is_open": bool(restaurant["is_open"]),
            "delivery_time": restaurant["delivery_time"],
            "area": restaurant["area"],
        },
        "items": state["items"],
        "bill": state["bill"],
        "coupon": state["coupon"],
        "coupon_code": state["coupon_code"],
        "coupon_error": state["coupon_error"],
        "cart_url": url_for("orders.cart"),
        "checkout_url": url_for("orders.checkout"),
        "item_map": {
            f"{item['dish_id']}:{item['portion']}": {
                "id": item["cart_item_id"],
                "quantity": item["quantity"],
            }
            for item in state["items"]
        },
    }


def _payload():
    return request.get_json(silent=True) or request.form


# ---------------------------------------------------------------------------
# Search suggestions
# ---------------------------------------------------------------------------


@bp.get("/suggest")
def suggest():
    q = (request.args.get("q") or "").strip()
    if len(q) < 1:
        return jsonify(ok=True, restaurants=[], dishes=[])
    like = f"%{q}%"
    db = get_db()
    restaurant_rows = db.execute(
        """SELECT id, name, cuisines, image, rating, delivery_time, area
           FROM restaurants
           WHERE name LIKE ? OR cuisines LIKE ?
           ORDER BY rating DESC LIMIT 5""",
        (like, like),
    ).fetchall()
    dish_rows = db.execute(
        """SELECT d.id, d.name, d.image, d.price_full, d.price_half, d.is_veg,
                  r.id AS restaurant_id, r.name AS restaurant_name
           FROM dishes d JOIN restaurants r ON r.id = d.restaurant_id
           WHERE d.name LIKE ? AND d.is_available = 1
           ORDER BY r.rating DESC LIMIT 5""",
        (like,),
    ).fetchall()
    return jsonify(
        ok=True,
        restaurants=[
            {
                "id": row["id"],
                "name": row["name"],
                "cuisines": row["cuisines"],
                "image": row["image"],
                "rating": row["rating"],
                "delivery_time": row["delivery_time"],
                "area": row["area"],
                "url": url_for("customer.restaurant_detail", restaurant_id=row["id"]),
            }
            for row in restaurant_rows
        ],
        dishes=[
            {
                "id": row["id"],
                "name": row["name"],
                "image": row["image"],
                "price": row["price_full"],
                "is_veg": bool(row["is_veg"]),
                "restaurant_id": row["restaurant_id"],
                "restaurant_name": row["restaurant_name"],
                "url": url_for("customer.restaurant_detail", restaurant_id=row["restaurant_id"]),
            }
            for row in dish_rows
        ],
    )


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------


@bp.get("/cart")
@customer_api
def cart_get():
    return jsonify(ok=True, cart=serialize_cart(get_cart_state(g.user["id"])))


@bp.post("/cart/add")
@customer_api
def cart_add():
    data = _payload()
    try:
        dish_id = int(data.get("dish_id") or 0)
        quantity = int(data.get("quantity") or 1)
        portion = str(data.get("portion") or "Full")
        replace = str(data.get("replace", "")).lower() in ("1", "true", "yes")
        state = add_to_cart(g.user["id"], dish_id, portion, quantity, replace=replace)
        return jsonify(ok=True, cart=serialize_cart(state))
    except (TypeError, ValueError):
        return jsonify(ok=False, error="That dish or quantity doesn't look right."), 400
    except CartError as exc:
        payload = {"ok": False, "error": exc.message, **exc.data}
        return jsonify(payload), exc.status


@bp.post("/cart/update")
@customer_api
def cart_update():
    data = _payload()
    try:
        item_id = int(data.get("item_id") or 0)
        quantity = int(data.get("quantity") or 0)
        state = update_cart_item(g.user["id"], item_id, quantity)
        return jsonify(ok=True, cart=serialize_cart(state))
    except (TypeError, ValueError):
        return jsonify(ok=False, error="That quantity doesn't look right."), 400
    except CartError as exc:
        return jsonify(ok=False, error=exc.message), exc.status


@bp.post("/cart/remove")
@customer_api
def cart_remove():
    data = _payload()
    try:
        item_id = int(data.get("item_id") or 0)
        state = remove_cart_item(g.user["id"], item_id)
        return jsonify(ok=True, cart=serialize_cart(state))
    except (TypeError, ValueError):
        return jsonify(ok=False, error="That cart item doesn't exist."), 400
    except CartError as exc:
        return jsonify(ok=False, error=exc.message), exc.status


@bp.post("/cart/instructions")
@customer_api
def cart_instructions():
    data = _payload()
    try:
        item_id = int(data.get("item_id") or 0)
        state = set_item_instructions(g.user["id"], item_id, str(data.get("instructions") or ""))
        return jsonify(ok=True, cart=serialize_cart(state))
    except (TypeError, ValueError):
        return jsonify(ok=False, error="That cart item doesn't exist."), 400
    except CartError as exc:
        return jsonify(ok=False, error=exc.message), exc.status


@bp.post("/cart/clear")
@customer_api
def cart_clear():
    clear_cart(g.user["id"])
    return jsonify(ok=True, cart=serialize_cart(None))


@bp.post("/cart/coupon")
@customer_api
def cart_coupon():
    data = _payload()
    try:
        state = apply_coupon(g.user["id"], str(data.get("code") or ""))
        return jsonify(ok=True, cart=serialize_cart(state))
    except CartError as exc:
        return jsonify(ok=False, error=exc.message), exc.status


@bp.post("/cart/coupon/remove")
@customer_api
def cart_coupon_remove():
    state = remove_coupon(g.user["id"])
    return jsonify(ok=True, cart=serialize_cart(state))


# ---------------------------------------------------------------------------
# Tracking + favorites
# ---------------------------------------------------------------------------


@bp.get("/orders/<int:order_id>/status")
@customer_api
def order_status(order_id: int):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not order:
        return jsonify(ok=False, error="Order not found."), 404
    if order["user_id"] != g.user["id"]:
        return jsonify(ok=False, error="That order isn't yours."), 403
    if order["payment_status"] == "pending" and order["payment_method"] != "Cash on Delivery":
        return jsonify(
            ok=False,
            payment_due=True,
            payment_url=url_for("orders.payment", order_id=order_id),
        ), 402

    order = advance_order(order_id)
    events = order_events(order_id)
    return jsonify(
        ok=True,
        order_id=order_id,
        code=order_code(order),
        status=order["status"],
        status_label=STATUS_LABELS.get(order["status"], order["status"]),
        current_index=status_index(order["status"]),
        can_cancel=can_cancel_order(order),
        can_review=can_review_order(order, g.user["id"]),
        cancel_url=url_for("orders.cancel", order_id=order_id),
        review_url=url_for("orders.review", order_id=order_id),
        partner={"name": order["delivery_partner"], "phone": order["delivery_partner_phone"]},
        events=[
            {
                "status": event["status"],
                "label": STATUS_LABELS.get(event["status"], event["status"]),
                "note": event["note"],
                "created_at": event["created_at"],
                "friendly_time": friendly_time(event["created_at"]),
            }
            for event in events
        ],
        updated_at=order["updated_at"],
    )


@bp.post("/favorites/<int:restaurant_id>")
@customer_api
def favorite_toggle(restaurant_id: int):
    db = get_db()
    restaurant = db.execute("SELECT id FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
    if not restaurant:
        return jsonify(ok=False, error="Restaurant not found."), 404
    existing = db.execute(
        "SELECT 1 FROM favorites WHERE user_id = ? AND restaurant_id = ?",
        (g.user["id"], restaurant_id),
    ).fetchone()
    if existing:
        db.execute(
            "DELETE FROM favorites WHERE user_id = ? AND restaurant_id = ?",
            (g.user["id"], restaurant_id),
        )
        favorited = False
    else:
        db.execute(
            "INSERT INTO favorites (user_id, restaurant_id) VALUES (?, ?)",
            (g.user["id"], restaurant_id),
        )
        favorited = True
    db.commit()
    return jsonify(ok=True, favorited=favorited)
