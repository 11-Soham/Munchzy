<div align="center">

# Munchzy 🍅

**A full-stack food delivery experience — hungry customers on one side, busy kitchens on the other.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0.3-000000?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![SQLite](https://img.shields.io/badge/SQLite-3-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Vanilla JS](https://img.shields.io/badge/Vanilla_JS-no_frameworks-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![License](https://img.shields.io/badge/License-MIT-2ea44f?style=for-the-badge)](LICENSE)

**Local-first · No accounts to create · Runs entirely on your machine**

</div>

---

## What is Munchzy?

Munchzy is a realistic, portfolio-ready food delivery web app in the spirit of Swiggy and Zomato. It ships with **25 seeded Bengaluru restaurants**, **450+ real dishes**, reviews, coupons, live order tracking and a separate restaurant-partner dashboard.

It is deliberately **not** a deployment-ready product. There is no payment gateway, no OTP service and no cloud dependency — every order, payment and delivery is simulated locally so the whole product can be explored in a few minutes.

> **One command to start:** `python app.py` → open **http://127.0.0.1:5000**

---

## Highlights

- 🍛 **25 restaurants, 451 dishes** across 12 categories and 13 Bengaluru neighbourhoods
- 👩‍🍳 **Two roles** — customers and restaurant owners, each with their own dashboard
- 🛒 **One-restaurant cart** with a proper Replace cart confirmation
- 🎟️ **Working coupons** with minimum order values, caps and first-order rules
- 🛵 **Live tracking** that advances on its own, plus owner-driven status updates
- ⭐ **Post-delivery reviews** that immediately appear on the restaurant page
- 🌙 **Dark mode**, skeleton loaders, toasts, animated scooter and responsive layouts
- 🧾 **Printable invoices** and full order history with reorder + cancel
- 🗃️ **SQLite auto-setup** — no migrations, no manual SQL, no seed scripts to remember

---

## Features

### For customers

| Area | What you can do |
| --- | --- |
| **Home** | Hero search, 12-category rail, Top rated / Fast delivery / Pure veg / Offers sections |
| **Discover** | Filter by cuisine, area, price, rating, veg type; sort by popularity, rating, delivery time or price |
| **Search** | Debounced live suggestions for both restaurants and dishes |
| **Restaurant pages** | Grouped menus, veg/non-veg markers, dish search, pure-veg toggle, Half/Full pricing |
| **Cart** | Slide-out cart drawer + full cart page, quantity steppers, cooking instructions, free-delivery progress |
| **Cross-restaurant carts** | Adding another restaurant's dish asks before replacing your current cart |
| **Coupons** | Apply and remove coupon codes with live validation messages |
| **Checkout** | Saved addresses, UPI / Card / Cash on Delivery choice and a simulated payment screen |
| **Tracking** | Auto-refreshing status timeline, animated scooter, delivery partner details, cancel-before-preparing |
| **Orders** | History, reorder, printable invoice, cancel eligible orders, review delivered orders |
| **Profile** | Edit details, change password, add / edit / delete / default multiple addresses |
| **Favourites** | Heart restaurants; they appear on a dedicated favourites page |
| **Extras** | Dark mode, toasts, skeleton loaders, empty states and a custom 404 |

### For restaurant owners

| Area | What you can do |
| --- | --- |
| **Onboarding** | Dedicated partner signup with restaurant details, timings and an uploaded or preset image |
| **Overview** | Today's orders, pending requests, revenue and bestsellers at a glance |
| **Store status** | Open / close the kitchen with one toggle — customers see it instantly |
| **Orders** | Accept, prepare, dispatch and deliver orders; statuses update the customer's tracker |
| **Menu** | Create, edit, reprice, mark sold out or delete dishes; Full only / Half only / Half + Full |
| **Categories** | Add and rename menu sections |
| **Reviews** | Read every review with a rating breakdown |
| **Insights** | 7-day revenue and order charts (Chart.js), top dishes table and daily breakdown |
| **Restaurant profile** | Edit description, cuisines, timings, area, offer and storefront image |

### Built-in polish

- Warm tomato / saffron / cream palette with rounded, food-first cards
- Google Fonts (Baloo 2 + Plus Jakarta Sans) with system fallbacks
- Hand-drawn local SVG logo, favicon, hero bowl and six restaurant fallbacks
- Sticky responsive navbar, mobile drawer navigation and an owner sidebar
- Accessible labels, focus styles, `aria-live` regions and reduced-motion support
- Print styles for invoices

---

## Demo accounts

The database is seeded automatically on first run.

| Role | Email | Password | Lands on |
| --- | --- | --- | --- |
| Customer | `customer@munchzy.com` | `Munchzy@123` | Storefront / cart |
| Restaurant owner | `owner@munchzy.com` | `Munchzy@123` | `/owner/` dashboard |

The demo owner runs **Hyderabadi Biryani House**, so log in as the owner to manage live orders from the demo customer.

You can also create a brand-new customer or restaurant account from the signup pages — they work immediately.

### Coupon codes

| Code | Offer | Minimum order | Notes |
| --- | --- | --- | --- |
| `WELCOME50` | 50% off, up to ₹100 | ₹199 | First order only |
| `MUNCHZY20` | 20% off, up to ₹150 | ₹299 | Works for everyone |
| `FREEDEL` | Free delivery | ₹149 | Delivery fee removed |

### How the bill is calculated

```
item total  = sum(unit price × quantity)
discount    = coupon discount (if valid)
delivery    = ₹0 when item total ≥ ₹499, otherwise ₹39
GST         = 5% of the discounted item total
platform    = ₹6
grand total = item total − discount + delivery + GST + platform fee
```

---

## Tech stack

| Layer | Choice |
| --- | --- |
| Backend | Python 3, Flask 3 |
| Database | SQLite (standard library `sqlite3`) |
| Templating | Jinja2 |
| Frontend | Semantic HTML, hand-written CSS, vanilla JavaScript |
| Charts | Chart.js 4 (CDN, owner insights only) |
| Auth | Flask sessions + `werkzeug.security` password hashes |
| Uploads | Local `static/uploads/` folder with extension checks |
| Config | `python-dotenv` + `.env` |

No React, no Tailwind, no build step, no Node required.

---

## Project structure

```text
munchzy/
├── app.py                     # App factory, config, filters, error pages
├── database.py                # SQLite schema, connection helpers, reset CLI
├── seed_data.py               # 25 restaurants, 451 dishes, users, reviews, orders
├── utils.py                   # Billing, cart, coupons, CSRF, decorators, uploads
├── requirements.txt
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
├── docs/
│   └── screenshots/           # Drop your own screenshots here
├── instance/                  # Created at runtime (git-ignored)
│   └── munchzy.db
├── routes/
│   ├── auth.py                # Login, customer signup, partner signup, logout
│   ├── customer.py            # Home, listing, restaurant menu, profile, addresses
│   ├── orders.py              # Cart, checkout, payment, tracking, history, reviews
│   ├── restaurant.py          # Owner dashboard, menu CRUD, orders, analytics
│   └── api.py                 # Suggestions, cart JSON, order status, favourites
├── templates/
│   ├── base.html
│   ├── partials/              # Navbar, footer, cart drawer, restaurant card
│   ├── auth/                  # Login + both signup journeys
│   ├── customer/              # Home, listing, menu, cart, checkout, tracking…
│   ├── restaurant/            # Owner shell, dashboard, menu, orders, insights…
│   └── errors/                # 400 / 403 / 404 / 500
└── static/
    ├── css/                   # main, nav, home, listing, restaurant, cart…
    ├── js/                    # main, restaurant, tracking, dashboard
    ├── images/                # Logo, favicon, hero art, SVG fallbacks
    └── uploads/               # Runtime image uploads (git-ignored)
```

---

## Setup

### Requirements

- Python **3.10+** (tested on 3.14)
- pip
- A modern browser

### Windows (PowerShell)

```powershell
git clone https://github.com/your-username/munchzy.git
cd munchzy

python -m venv .venv
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
copy .env.example .env

python app.py
```

### macOS / Linux

```bash
git clone https://github.com/your-username/munchzy.git
cd munchzy

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env

python app.py
```

Open **http://127.0.0.1:5000**.

On first launch Munchzy creates `instance/munchzy.db`, applies the schema and seeds all demo data automatically. There is nothing else to run.

### Useful commands

```bash
# Reset the database and reseed all demo data
flask --app app init-db

# Quick health check
curl http://127.0.0.1:5000/health
```

### Environment variables

Copy `.env.example` to `.env`:

```dotenv
SECRET_KEY=change-this-secret-key
DEBUG=True
```

Use a random string for `SECRET_KEY` if you like; `DEBUG=True` enables auto-reload. Set `DEBUG=False` for a quieter run.

---

## A five-minute walkthrough

1. **Browse as a guest.** Open the home page, try the “biryani” suggestion in the navbar search and apply a couple of filters on the listing page.
2. **Log in as the customer** (`customer@munchzy.com` / `Munchzy@123`).
3. Open a restaurant, switch between **Full** and **Half** portions and add a couple of dishes. Open the cart drawer and adjust quantities.
4. Add a dish from a **different restaurant** to see the Replace cart confirmation.
5. On the cart page, apply **`MUNCHZY20`** and watch the bill recalculate.
6. Check out with **UPI**, complete the fake payment, then land on the tracking page.
7. Keep the tracker open. New orders auto-advance every ~25 seconds. You can also log in as the owner in a second browser window and move the order through **Accepted → Preparing → Out for delivery → Delivered** — the customer tracker picks it up within a few seconds.
8. Once delivered, rate the order. The review appears on the restaurant page immediately.
9. Log in as the owner to explore the dashboard, toggle the kitchen open/closed, edit the menu and view the 7-day insights.
10. Try **dark mode**, mobile widths and a printable invoice.

> **Payment note:** UPI and card payments are fake. The payment page marks an order as paid after you click “Pay”, and cancellations of paid orders are marked as refunded. No real money, card data or UPI IDs are ever collected.

---

## Screenshots

Screenshots are intentionally **not** committed. Add your own captures to `docs/screenshots/` and update the table below.

| Screen | Suggested file |
| --- | --- |
| Home page | `docs/screenshots/home.png` |
| Restaurant menu | `docs/screenshots/restaurant.png` |
| Cart & coupons | `docs/screenshots/cart.png` |
| Live tracking | `docs/screenshots/tracking.png` |
| Owner dashboard | `docs/screenshots/owner-dashboard.png` |
| Owner insights | `docs/screenshots/owner-insights.png` |
| Dark mode | `docs/screenshots/dark-mode.png` |

Suggested capture size: **1440 × 900** or **390 × 844** for mobile shots.

---

## Data model at a glance

```text
users ──< addresses
  │
  ├──< carts ──< cart_items >── dishes >── restaurants
  ├──< orders ──< order_items           │
  │       └────< order_events           │
  ├──< reviews >────────────────────────┘
  └──< favorites >──────────────────────┘

restaurants ──< menu_categories
           └──< dishes
coupons (standalone, applied by code)
```

- Passwords are stored as Werkzeug PBKDF2 hashes, never plain text.
- CSRF protection is enabled for every non-GET request (forms and fetch calls).
- Role decorators keep customers out of `/owner/` and owners out of cart checkout.
- The SQLite file and uploaded images are git-ignored; the app recreates them.

---

## Design notes

- **Server-rendered first, JavaScript second.** Pages work without JS for browsing; the cart and tracker enhance the experience.
- **One cart, one restaurant.** `add_to_cart` returns a `409` conflict with the current and incoming restaurant; the UI handles replacement explicitly.
- **Owner wins.** Auto-advance is disabled the moment a restaurant changes an order status manually, so the kitchen is always in control.
- **Local images with graceful fallbacks.** Seeded photos use Unsplash URLs; if an image fails, an inline SVG fallback loads instantly. New restaurants can use one of six hand-drawn defaults.
- **No build pipeline.** CSS is split by page area and loaded as plain files; every JS file is a small IIFE.

---

## Future improvements

- Real payment gateway and webhook-driven order states
- OTP / email verification and password reset
- Restaurant search ranking with geolocation and delivery-radius checks
- Menu option groups (size, spice level, add-ons) and per-item availability by time
- Push notifications or WebSockets instead of polling
- Admin moderation dashboard and restaurant approval flow
- Automated tests with pytest + Playwright screenshots
- Docker Compose setup and a PostgreSQL adapter

---

## Author

**Your Name**

- GitHub: [@your-username](https://github.com/your-username)
- LinkedIn: [in/your-username](https://www.linkedin.com/in/your-username/)
- Portfolio: [your-site.dev](https://your-site.dev)

> Replace the placeholders above with your own links before publishing.

---

## License

Released under the [MIT License](LICENSE).

Munchzy is a demo project. It is not affiliated with Swiggy, Zomato or any real restaurant. Restaurant names, addresses, prices, reviews and delivery partners are fictional or used for demonstration only.
