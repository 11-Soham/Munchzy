"""SQLite setup for Munchzy.

The database file is created on first run, the schema is applied and a rich
set of demo restaurants is seeded automatically.  Nothing needs to be
committed to git - `instance/munchzy.db` is ignored on purpose.
"""

from __future__ import annotations

import sqlite3

import click
from flask import current_app, g

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    role          TEXT NOT NULL CHECK (role IN ('customer', 'owner')),
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    mobile        TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS addresses (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label      TEXT NOT NULL DEFAULT 'Home',
    house      TEXT NOT NULL,
    street     TEXT NOT NULL,
    area       TEXT NOT NULL,
    city       TEXT NOT NULL,
    pincode    TEXT NOT NULL,
    is_default INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS restaurants (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id      INTEGER UNIQUE REFERENCES users(id) ON DELETE SET NULL,
    name          TEXT NOT NULL,
    cuisines      TEXT NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    address       TEXT NOT NULL,
    area          TEXT NOT NULL,
    city          TEXT NOT NULL DEFAULT 'Bengaluru',
    rating        REAL NOT NULL DEFAULT 4.2,
    rating_count  INTEGER NOT NULL DEFAULT 0,
    delivery_time INTEGER NOT NULL DEFAULT 35,
    price_for_two INTEGER NOT NULL DEFAULT 400,
    opening_time  TEXT NOT NULL DEFAULT '10:00',
    closing_time  TEXT NOT NULL DEFAULT '23:00',
    veg_type      TEXT NOT NULL DEFAULT 'both' CHECK (veg_type IN ('veg', 'nonveg', 'both')),
    image         TEXT NOT NULL,
    offer         TEXT NOT NULL DEFAULT '',
    is_open       INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS menu_categories (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    name          TEXT NOT NULL,
    sort_order    INTEGER NOT NULL DEFAULT 0,
    UNIQUE (restaurant_id, name)
);

CREATE TABLE IF NOT EXISTS dishes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    restaurant_id  INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    name           TEXT NOT NULL,
    description    TEXT NOT NULL DEFAULT '',
    category       TEXT NOT NULL DEFAULT 'Recommended',
    is_veg         INTEGER NOT NULL DEFAULT 1,
    image          TEXT NOT NULL DEFAULT '',
    price_full     INTEGER NOT NULL,
    price_half     INTEGER,
    selling_type   TEXT NOT NULL DEFAULT 'full' CHECK (selling_type IN ('full', 'half', 'both')),
    is_available   INTEGER NOT NULL DEFAULT 1,
    is_recommended INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS coupons (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    code             TEXT NOT NULL UNIQUE COLLATE NOCASE,
    description      TEXT NOT NULL,
    discount_type    TEXT NOT NULL CHECK (discount_type IN ('percent', 'flat', 'delivery')),
    value            REAL NOT NULL,
    min_order        INTEGER NOT NULL DEFAULT 0,
    max_discount     INTEGER,
    first_order_only INTEGER NOT NULL DEFAULT 0,
    is_active        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS carts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    restaurant_id INTEGER REFERENCES restaurants(id) ON DELETE CASCADE,
    coupon_code   TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS cart_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    cart_id      INTEGER NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
    dish_id      INTEGER NOT NULL REFERENCES dishes(id) ON DELETE CASCADE,
    portion      TEXT NOT NULL DEFAULT 'Full' CHECK (portion IN ('Half', 'Full')),
    quantity     INTEGER NOT NULL DEFAULT 1,
    instructions TEXT NOT NULL DEFAULT '',
    UNIQUE (cart_id, dish_id, portion)
);

CREATE TABLE IF NOT EXISTS orders (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id                 INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    restaurant_id           INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    address_text            TEXT NOT NULL,
    status                  TEXT NOT NULL DEFAULT 'placed'
                            CHECK (status IN ('placed', 'accepted', 'preparing', 'out_for_delivery', 'delivered', 'cancelled')),
    payment_method          TEXT NOT NULL,
    payment_status          TEXT NOT NULL DEFAULT 'pending',
    item_total              INTEGER NOT NULL,
    delivery_fee            INTEGER NOT NULL,
    gst                     INTEGER NOT NULL,
    platform_fee            INTEGER NOT NULL,
    discount                INTEGER NOT NULL DEFAULT 0,
    grand_total             INTEGER NOT NULL,
    coupon_code             TEXT,
    delivery_partner        TEXT,
    delivery_partner_phone  TEXT,
    auto_track              INTEGER NOT NULL DEFAULT 1,
    created_at              TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at              TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    delivered_at            TEXT
);

CREATE TABLE IF NOT EXISTS order_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    dish_id      INTEGER REFERENCES dishes(id) ON DELETE SET NULL,
    name         TEXT NOT NULL,
    portion      TEXT NOT NULL DEFAULT 'Full',
    unit_price   INTEGER NOT NULL,
    quantity     INTEGER NOT NULL,
    instructions TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS order_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    status     TEXT NOT NULL,
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS reviews (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    order_id      INTEGER UNIQUE REFERENCES orders(id) ON DELETE SET NULL,
    rating        INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment       TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS favorites (
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    PRIMARY KEY (user_id, restaurant_id)
);

CREATE INDEX IF NOT EXISTS idx_dishes_restaurant ON dishes(restaurant_id);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_restaurant ON orders(restaurant_id);
CREATE INDEX IF NOT EXISTS idx_reviews_restaurant ON reviews(restaurant_id);
CREATE INDEX IF NOT EXISTS idx_addresses_user ON addresses(user_id);
"""


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE"],
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create the schema and seed the demo data on an empty database."""
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()

    existing = db.execute("SELECT COUNT(*) AS n FROM restaurants").fetchone()["n"]
    if existing == 0:
        from seed_data import seed_database

        seed_database(db)
        current_app.logger.info("Munchzy demo data seeded.")


@click.command("init-db")
def init_db_command():
    """Clear existing data and recreate + reseed the database."""
    db = get_db()
    db.executescript(
        """
        DROP TABLE IF EXISTS favorites;
        DROP TABLE IF EXISTS reviews;
        DROP TABLE IF EXISTS order_events;
        DROP TABLE IF EXISTS order_items;
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS cart_items;
        DROP TABLE IF EXISTS carts;
        DROP TABLE IF EXISTS coupons;
        DROP TABLE IF EXISTS dishes;
        DROP TABLE IF EXISTS menu_categories;
        DROP TABLE IF EXISTS restaurants;
        DROP TABLE IF EXISTS addresses;
        DROP TABLE IF EXISTS users;
        """
    )
    db.commit()
    init_db()
    click.echo("Munchzy database reset with fresh demo data.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
