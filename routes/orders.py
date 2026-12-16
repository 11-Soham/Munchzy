"""Cart forms, checkout, payments, order history and live tracking."""

from __future__ import annotations

import random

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
from utils import (
    BENGALURU_AREAS,
    DELIVERY_PARTNERS,
    PAYMENT_METHODS,
    STATUS_LABELS,
    CartError,
    add_to_cart,
    advance_order,
    apply_coupon,
    can_cancel_order,
    can_review_order,
    clear_cart,
    customer_required,
    friendly_time,
    get_cart_state,
    log_order_event,
    now_str,
    order_code,
    order_events,
    remove_cart_item,
    remove_coupon,
    set_item_instructions,
    status_index,
    update_cart_item,
)

bp = Blueprint("orders", __name__)


def _load_order(order_id: int):
    order = get_db().execute(
        """SELECT o.*, r.name AS restaurant_name, r.image AS restaurant_image,
                  r.area AS restaurant_area, r.delivery_time, r.address AS restaurant_address
           FROM orders o JOIN restaurants r ON r.id = o.restaurant_id
           WHERE o.id = ?""",
        (order_id,),
    ).fetchone()
    if not order:
        abort(404)
    if order["user_id"] != g.user["id"]:
        abort(403)
    return order


def _order_items(order_id: int):
    return get_db().execute(
        "SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (order_id,)
    ).fetchall()


def _payment_is_due(order) -> bool:
    return order["payment_status"] == "pending" and order["payment_method"] != "Cash on Delivery"


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------


@bp.route("/cart")
@customer_required
def cart():
    state = get_cart_state(g.user["id"])
    coupons = get_db().execute(
        "SELECT * FROM coupons WHERE is_active = 1 ORDER BY min_order"
    ).fetchall()
    if not state:
        return render_template(
            "customer/cart.html",
            page_title="Your cart",
            body_class="cart-page",
            state=None,
            coupons=coupons,
        )
    if state["restaurant"] and not state["restaurant"]["is_open"]:
        flash(f"{state['restaurant']['name']} is currently closed. You can still keep your cart for later.", "info")
    return render_template(
        "customer/cart.html",
        page_title="Your cart",
        body_class="cart-page",
        state=state,
        coupons=coupons,
    )


@bp.post("/cart/item/<int:item_id>/update")
@customer_required
def cart_update(item_id: int):
    try:
        quantity = int(request.form.get("quantity") or 0)
        update_cart_item(g.user["id"], item_id, quantity)
    except (ValueError, CartError) as exc:
        flash(
            exc.message if isinstance(exc, CartError) else "That quantity doesn't look right.",
            "error",
        )
    return redirect(url_for("orders.cart"))


@bp.post("/cart/item/<int:item_id>/remove")
@customer_required
def cart_remove(item_id: int):
    try:
        remove_cart_item(g.user["id"], item_id)
        flash("Item removed from your cart.", "info")
    except CartError as exc:
        flash(exc.message, "error")
    return redirect(url_for("orders.cart"))


@bp.post("/cart/item/<int:item_id>/instructions")
@customer_required
def cart_instructions(item_id: int):
    try:
        set_item_instructions(g.user["id"], item_id, request.form.get("instructions") or "")
        flash("Cooking instructions saved. 👨‍🍳", "success")
    except CartError as exc:
        flash(exc.message, "error")
    return redirect(url_for("orders.cart"))


@bp.post("/cart/coupon")
@customer_required
def cart_coupon():
    try:
        apply_coupon(g.user["id"], request.form.get("code") or "")
        flash("Coupon applied! Your bill just got friendlier. 🎉", "success")
    except CartError as exc:
        flash(exc.message, "error")
    return redirect(url_for("orders.cart"))


@bp.post("/cart/coupon/remove")
@customer_required
def cart_coupon_remove():
    remove_coupon(g.user["id"])
    flash("Coupon removed.", "info")
    return redirect(url_for("orders.cart"))


@bp.post("/cart/clear")
@customer_required
def cart_clear():
    clear_cart(g.user["id"])
    flash("Cart cleared. Fresh start!", "info")
    return redirect(url_for("orders.cart"))


# ---------------------------------------------------------------------------
# Checkout + simulated payment
# ---------------------------------------------------------------------------


@bp.route("/checkout")
@customer_required
def checkout():
    state = get_cart_state(g.user["id"])
    if not state:
        flash("Your cart is empty. Let's find something tasty first.", "info")
        return redirect(url_for("customer.restaurants"))
    if not state["restaurant"]["is_open"]:
        flash(f"{state['restaurant']['name']} is closed right now, so checkout is paused.", "error")
        return redirect(url_for("orders.cart"))
    addresses = get_db().execute(
        "SELECT * FROM addresses WHERE user_id = ? ORDER BY is_default DESC, id",
        (g.user["id"],),
    ).fetchall()
    if not addresses:
        flash("Add a delivery address before checking out.", "info")
        return redirect(url_for("customer.profile"))
    return render_template(
        "customer/checkout.html",
        page_title="Checkout",
        body_class="checkout-page",
        state=state,
        addresses=addresses,
        areas=BENGALURU_AREAS,
    )


@bp.post("/checkout/place")
@customer_required
def place_order():
    db = get_db()
    state = get_cart_state(g.user["id"])
    if not state:
        flash("Your cart is empty.", "error")
        return redirect(url_for("orders.cart"))
    if not state["restaurant"]["is_open"]:
        flash(f"{state['restaurant']['name']} just closed. Your cart is safe, but checkout can't continue.", "error")
        return redirect(url_for("orders.cart"))

    address_id = request.form.get("address_id", type=int)
    address = db.execute(
        "SELECT * FROM addresses WHERE id = ? AND user_id = ?", (address_id, g.user["id"])
    ).fetchone()
    if not address:
        flash("Choose a delivery address (or add a new one).", "error")
        return redirect(url_for("orders.checkout"))

    payment_method = request.form.get("payment_method") or ""
    if payment_method not in PAYMENT_METHODS:
        flash("Choose how you'd like to pay.", "error")
        return redirect(url_for("orders.checkout"))

    unavailable = db.execute(
        """SELECT d.name FROM cart_items ci JOIN dishes d ON d.id = ci.dish_id
           JOIN carts c ON c.id = ci.cart_id
           WHERE c.user_id = ? AND d.is_available = 0""",
        (g.user["id"],),
    ).fetchall()
    if unavailable:
        names = ", ".join(row["name"] for row in unavailable[:3])
        flash(f"Sorry, {names} just sold out. Please remove it from your cart and try again.", "error")
        return redirect(url_for("orders.cart"))

    bill = state["bill"]
    coupon_code = state["coupon_code"] if state["coupon"] and not state["coupon_error"] else None
    address_text = f"{address['house']}, {address['street']}, {address['area']}, {address['city']} - {address['pincode']}"
    partner = random.choice(DELIVERY_PARTNERS)
    payment_status = "cod" if payment_method == "Cash on Delivery" else "pending"

    cur = db.execute(
        """
        INSERT INTO orders
            (user_id, restaurant_id, address_text, status, payment_method, payment_status,
             item_total, delivery_fee, gst, platform_fee, discount, grand_total, coupon_code,
             delivery_partner, delivery_partner_phone, auto_track, created_at, updated_at)
        VALUES (?, ?, ?, 'placed', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
        """,
        (
            g.user["id"], state["restaurant"]["id"], address_text, payment_method, payment_status,
            bill["item_total"], bill["delivery_fee"], bill["gst"], bill["platform_fee"],
            bill["discount"], bill["grand_total"], coupon_code, partner[0], partner[1],
            now_str(), now_str(),
        ),
    )
    order_id = cur.lastrowid
    for item in state["items"]:
        db.execute(
            """INSERT INTO order_items (order_id, dish_id, name, portion, unit_price, quantity, instructions)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (order_id, item["dish_id"], item["name"], item["portion"], item["unit_price"],
             item["quantity"], item["instructions"]),
        )
    log_order_event(db, order_id, "placed", ORDER_PLACED_NOTE)
    # The cart is now an order - empty it out.
    cart = db.execute("SELECT id FROM carts WHERE user_id = ?", (g.user["id"],)).fetchone()
    if cart:
        db.execute("DELETE FROM cart_items WHERE cart_id = ?", (cart["id"],))
        db.execute("DELETE FROM carts WHERE id = ?", (cart["id"],))
    db.commit()

    if payment_method == "Cash on Delivery":
        flash("Order placed! Pay in cash when it arrives. 🛵", "success")
        return redirect(url_for("orders.confirmation", order_id=order_id))
    return redirect(url_for("orders.payment", order_id=order_id))


ORDER_PLACED_NOTE = "Order placed. Waiting for the restaurant to accept."


@bp.route("/payment/<int:order_id>", methods=("GET", "POST"))
@customer_required
def payment(order_id: int):
    order = _load_order(order_id)
    if order["payment_status"] != "pending" or order["payment_method"] == "Cash on Delivery":
        return redirect(url_for("orders.confirmation", order_id=order_id))

    if request.method == "POST":
        db = get_db()
        db.execute(
            "UPDATE orders SET payment_status = 'paid', updated_at = ? WHERE id = ?",
            (now_str(), order_id),
        )
        log_order_event(
            db, order_id, "placed",
            f"Payment of {order_code(order)} received via {order['payment_method']} (simulated).",
        )
        db.commit()
        flash("Payment successful! Your food is on its way to the kitchen. ✅", "success")
        return redirect(url_for("orders.confirmation", order_id=order_id))

    items = _order_items(order_id)
    return render_template(
        "customer/payment.html",
        page_title="Payment",
        body_class="payment-page",
        order=order,
        items=items,
    )


@bp.route("/orders/<int:order_id>/confirmation")
@customer_required
def confirmation(order_id: int):
    order = _load_order(order_id)
    if _payment_is_due(order):
        flash("Finish the payment to confirm your order.", "info")
        return redirect(url_for("orders.payment", order_id=order_id))
    items = _order_items(order_id)
    return render_template(
        "customer/confirmation.html",
        page_title=f"Order {order_code(order)} confirmed",
        body_class="confirmation-page",
        order=order,
        items=items,
    )


# ---------------------------------------------------------------------------
# Tracking, history, invoice, cancel, reorder, reviews
# ---------------------------------------------------------------------------


@bp.route("/orders/<int:order_id>/track")
@customer_required
def track(order_id: int):
    order = _load_order(order_id)
    if _payment_is_due(order):
        flash("Finish the payment to start tracking this order.", "info")
        return redirect(url_for("orders.payment", order_id=order_id))
    advance_order(order_id)
    order = _load_order(order_id)
    events = order_events(order_id)
    times = {event["status"]: event["created_at"] for event in events}
    items = _order_items(order_id)
    return render_template(
        "customer/track.html",
        page_title=f"Track {order_code(order)}",
        body_class="track-page",
        order=order,
        items=items,
        events=events,
        step_times=times,
        current_index=status_index(order["status"]),
        can_cancel=can_cancel_order(order),
        can_review=can_review_order(order, g.user["id"]),
    )


@bp.route("/orders")
@customer_required
def history():
    db = get_db()
    status_filter = request.args.get("status", "all")
    where = ["o.user_id = ?"]
    params = [g.user["id"]]
    if status_filter == "active":
        where.append("o.status IN ('placed','accepted','preparing','out_for_delivery')")
    elif status_filter in ("delivered", "cancelled"):
        where.append("o.status = ?")
        params.append(status_filter)
    orders_rows = db.execute(
        f"""SELECT o.*, r.name AS restaurant_name, r.image AS restaurant_image,
                   r.area AS restaurant_area,
                   (SELECT COUNT(*) FROM order_items oi WHERE oi.order_id = o.id) AS item_count
            FROM orders o JOIN restaurants r ON r.id = o.restaurant_id
            WHERE {' AND '.join(where)}
            ORDER BY o.created_at DESC""",
        params,
    ).fetchall()
    reviewed = {
        row["order_id"]
        for row in db.execute(
            "SELECT order_id FROM reviews WHERE user_id = ? AND order_id IS NOT NULL",
            (g.user["id"],),
        ).fetchall()
    }
    order_list = []
    for row in orders_rows:
        item = dict(row)
        item["can_review"] = row["status"] == "delivered" and row["id"] not in reviewed
        item["can_cancel"] = can_cancel_order(row)
        order_list.append(item)
    return render_template(
        "customer/orders.html",
        page_title="Your orders",
        body_class="orders-page",
        orders=order_list,
        filter=status_filter,
    )


@bp.post("/orders/<int:order_id>/cancel")
@customer_required
def cancel(order_id: int):
    db = get_db()
    order = _load_order(order_id)
    if not can_cancel_order(order):
        flash("Too late to cancel - the kitchen has already started preparing your food.", "error")
        return redirect(url_for("orders.track", order_id=order_id))
    payment_status = "refunded" if order["payment_status"] == "paid" else order["payment_status"]
    db.execute(
        "UPDATE orders SET status = 'cancelled', payment_status = ?, auto_track = 0, updated_at = ? WHERE id = ?",
        (payment_status, now_str(), order_id),
    )
    log_order_event(db, order_id, "cancelled", "Order cancelled by customer before preparation started.")
    db.commit()
    flash("Order cancelled. Any simulated payment has been refunded. 💸", "success")
    return redirect(url_for("orders.track", order_id=order_id))


@bp.post("/orders/<int:order_id>/reorder")
@customer_required
def reorder(order_id: int):
    order = _load_order(order_id)
    db = get_db()
    items = db.execute(
        """SELECT oi.*, d.id AS live_dish_id, d.is_available, r.name AS restaurant_name
           FROM order_items oi
           LEFT JOIN dishes d ON d.id = oi.dish_id
           JOIN restaurants r ON r.id = ?
           WHERE oi.order_id = ?""",
        (order["restaurant_id"], order_id),
    ).fetchall()
    if not items:
        flash("We couldn't find those items anymore.", "error")
        return redirect(url_for("orders.history"))

    added = 0
    skipped = []
    first = True
    for item in items:
        if not item["live_dish_id"] or not item["is_available"]:
            skipped.append(item["name"])
            continue
        try:
            add_to_cart(
                g.user["id"], item["live_dish_id"], item["portion"], item["quantity"],
                replace=first,
            )
            added += 1
            first = False
        except CartError as exc:
            if added == 0:
                flash(exc.message, "error")
                return redirect(url_for("orders.history"))
            skipped.append(item["name"])
    if added:
        message = "Your old favourites are back in the cart. 🛒"
        if skipped:
            message += f" ({', '.join(skipped[:2])} weren't available.)"
        flash(message, "success")
        return redirect(url_for("orders.cart"))
    flash("None of those dishes are available right now. Try the menu instead.", "error")
    return redirect(url_for("customer.restaurant_detail", restaurant_id=order["restaurant_id"]))


@bp.route("/orders/<int:order_id>/invoice")
@customer_required
def invoice(order_id: int):
    order = _load_order(order_id)
    items = _order_items(order_id)
    customer = get_db().execute("SELECT * FROM users WHERE id = ?", (g.user["id"],)).fetchone()
    return render_template(
        "customer/invoice.html",
        page_title=f"Invoice {order_code(order)}",
        body_class="invoice-page",
        order=order,
        items=items,
        customer=customer,
    )


@bp.route("/orders/<int:order_id>/review", methods=("GET", "POST"))
@customer_required
def review(order_id: int):
    order = _load_order(order_id)
    db = get_db()
    existing = db.execute(
        "SELECT * FROM reviews WHERE order_id = ? AND user_id = ?", (order_id, g.user["id"])
    ).fetchone()
    if order["status"] != "delivered":
        flash("You can review once your order is delivered.", "info")
        return redirect(url_for("orders.track", order_id=order_id))
    if existing:
        flash("You've already reviewed this order. Thank you!", "info")
        return redirect(url_for("orders.history"))

    if request.method == "POST":
        try:
            rating = int(request.form.get("rating") or 0)
        except ValueError:
            rating = 0
        comment = (request.form.get("comment") or "").strip()[:500]
        if rating not in (1, 2, 3, 4, 5):
            flash("Pick a star rating from 1 to 5.", "error")
        else:
            db.execute(
                """INSERT INTO reviews (restaurant_id, user_id, order_id, rating, comment, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (order["restaurant_id"], g.user["id"], order_id, rating, comment, now_str()),
            )
            db.commit()
            flash("Thanks for the review! Your feedback helps the kitchen grow. ⭐", "success")
            return redirect(url_for("customer.restaurant_detail", restaurant_id=order["restaurant_id"]))

    items = _order_items(order_id)
    return render_template(
        "customer/review.html",
        page_title="Rate your order",
        body_class="review-page",
        order=order,
        items=items,
    )
