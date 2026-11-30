# E-Commerce API

A complete online shop backend built with **FastAPI**, **PostgreSQL** and **Stripe**, with server-rendered shop and admin pages on top. This is my build of the [roadmap.sh E-Commerce API project](https://roadmap.sh/projects/ecommerce-api), done to learn backend development properly: design first, tests first, one step at a time.

**What it does**

- Customers register, log in, browse and search products, manage a cart, pay through Stripe Checkout and see their order history.
- Admins add and edit products (price, stock, category, visibility) and ship paid orders.
- Payment is confirmed only by Stripe's signed webhook, never by the browser.

It runs as one FastAPI service: a JSON API for clients, plus HTML pages under `/shop` for the browser.

---

## Screenshots

**Shop**: search, category filter, sort; out-of-stock items are marked.

![The shop page with six products](docs/screenshots/shop.png)

**Cart**: live prices, quantity changes, subtotal, checkout through Stripe.

![The cart with two products and a subtotal](docs/screenshots/cart.png)

**Admin orders**: every customer's orders, a status filter, and "Mark shipped" on paid orders only.

![The admin order list with pending, paid, cancelled and shipped orders](docs/screenshots/admin-orders.png)

---

## Contents

- [Screenshots](#screenshots)
- [Tech stack](#tech-stack)
- [How I built it](#how-i-built-it)
- [What I learned](#what-i-learned)
- [Getting started](#getting-started)
- [Trying a purchase](#trying-a-purchase)
- [API overview](#api-overview)
- [Running the tests](#running-the-tests)
- [Project structure](#project-structure)
- [What's next](#whats-next)

---

## Tech stack

| Job | Tool |
|---|---|
| Language | Python 3.14 |
| Web framework | FastAPI (Uvicorn via `fastapi dev` / `fastapi run`) |
| Database | PostgreSQL 17 in Docker Compose |
| ORM and migrations | SQLAlchemy 2, Alembic |
| Validation | pydantic 2, pydantic-settings |
| Auth | JWT (PyJWT), Argon2 password hashing (pwdlib) |
| Payments | Stripe Checkout and webhooks (test mode) |
| Pages | Jinja2 templates, no JavaScript |
| Tooling | uv, pytest, ruff |

---

## How I built it

### 1. Design before code

Before writing any code I wrote [DESIGN.md](DESIGN.md): scope, data model, every endpoint, the cart and checkout rules, the order status machine, and a build order. As the project went on, every non-obvious choice went into its **decisions log** with the reason behind it, for example why a cart line keeps no price, why stock is reserved at checkout, or why an admin may only move an order from `paid` to `shipped`.

### 2. One step at a time

I followed the build order in the design document. Each step had a "done when" condition and ended in a commit:

| Step | What I built | Done |
|---|---|---|
| 0 | Project setup: Docker Compose for PostgreSQL, `.env`, design document | 2026-11-18 |
| 1 | Skeleton: config, database session, Alembic, central error handler, `GET /health` | 2026-11-19 |
| 2 | Users and auth: register, login, JWT, `GET /me`, admin guard, admin seed script | 2026-11-23 |
| 3–4 | Products and categories, admin CRUD with soft delete, search with filters, a whitelisted sort and pagination | 2026-11-25 |
| 5 | Cart: add, change, remove, live prices, stock and availability warnings | 2026-11-26 |
| 6 | Orders: checkout that snapshots prices and reserves stock in one transaction | 2026-11-26 |
| 7 | Stripe Checkout Sessions, signed webhooks, idempotent event handling, stock released on expiry | 2026-11-27 |
| 8 | Order history, admin order list with status filter, guarded status changes | 2026-11-27 |
| 9 | Shop pages (browse, cart, checkout, orders, login) and admin pages (orders, products) | 2026-11-30 |

### 3. Tests first

For each step I wrote the tests before the code and ran them to see them **fail for the right reason**. Then I wrote the code until they passed. The suite now has **158 tests** that run against a real PostgreSQL test database. Each test runs inside a transaction that is rolled back, so tests never see each other's rows or touch development data.

Some things only show up in special tests:

- **Concurrency.** Two checkouts race for the last item in stock (`tests/test_checkout_race.py`). Row locks (`SELECT … FOR UPDATE`) make sure the item is never sold twice.
- **Commits.** The normal tests share one session with the app, so they cannot notice a missing `commit()`. A few tests use a separate committing client and check the result from a fresh session.
- **Stripe.** Tests replace Stripe with a fake, and webhook tests sign their payloads the way Stripe does.

### 4. Checked by hand as well

At the end of each step I also checked the behaviour by hand: with `curl` and the `/docs` page for the API, and in the browser for the pages. For payments that meant real Stripe test payments, with webhooks forwarded by the Stripe CLI. I also checked that replaying a webhook changes nothing.

---

## What I learned

Some lessons I won't forget, most of them from bugs I hit along the way:

- **The webhook is the only proof of payment.** Anyone can open the "success" URL. The order page says "paid" only after Stripe's signed webhook has marked the order. Event IDs are stored, so a replayed webhook is a no-op.
- **Stripe's API changes.** A newer Stripe API version rejected `payment_method_types`, so I switched to `allowed_payment_method_types`. The current Stripe CLI also needs `--events` on `stripe listen`. Reading the error and the changelog fixed both faster than guessing.
- **Money is integer cents.** `int(19.99 * 100)` is `1998`. The admin form takes dollars and converts them with integer math only.
- **N+1 queries are easy to write.** Listing orders with their items took 22 queries before `selectinload` and 3 after.
- **A test that is never collected never fails.** A stray `@pytest.fixture` decorator silently turned one of my tests into a fixture. The test count dropped by one and nothing went red. I now compare test counts, not just colours.
- **A test can pass for the wrong reason.** A test that follows redirects can pass because the page it lands on is guarded, even when the route itself is not. And a JSON error can contain the same message as the HTML page I meant to test. Assert on the status *and* on what kind of response came back.
- **Web security basics, in practice:**
  - `HttpOnly` and `SameSite=Lax` cookies;
  - an open-redirect check on `?next=`;
  - template autoescaping against XSS;
  - ignoring `role` on registration (mass assignment);
  - `404`, not `403`, for another user's order, so order IDs leak nothing.
- **Write down decisions.** The decisions log made it easy to come back after a break and still know *why* the code looks the way it does.

---

## Getting started

### Prerequisites

- [uv](https://docs.astral.sh/uv/)
- [Docker](https://www.docker.com/) (for PostgreSQL)
- [Stripe CLI](https://docs.stripe.com/stripe-cli) and a Stripe account in **test mode** (only needed for payments)

### Setup

```bash
# 1. Configuration
cp .env.example .env
#    Fill in JWT_SECRET (openssl rand -hex 32) and your Stripe test key (sk_test_...).

# 2. Database
docker compose up -d db
docker compose exec db createdb -U ecom ecommerce_test   # the test database (user from .env)

# 3. Dependencies and schema
uv sync
uv run alembic upgrade head

# 4. Demo data and an admin account
uv run python -m scripts.seed
uv run python -m scripts.create_admin admin@example.com   # asks for a password

# 5. Run
uv run fastapi dev
```

Then open:

- **http://localhost:8000/**: the shop (redirects to `/shop`)
- **http://localhost:8000/docs**: interactive API documentation

---

## Trying a purchase

In a second terminal, forward Stripe's webhooks to the app:

```bash
stripe listen --events checkout.session.completed,checkout.session.expired \
  --forward-to localhost:8000/webhooks/stripe
```

Put the `whsec_...` secret it prints into `STRIPE_WEBHOOK_SECRET` in `.env`, then restart the server. Now:

1. Register on `/shop/register`, open a product and add it to the cart.
2. Click **Check out** and pay with the test card `4242 4242 4242 4242` (any future date, any CVC).
3. Stripe sends you back to your order page. It turns to **paid** once the webhook arrives.
4. Log in as the admin, open **Admin**, and click **Mark shipped**.

---

## API overview

All JSON errors share one shape: `{"error": {"code", "message", "details"}}`. Full rules are in [DESIGN.md](DESIGN.md), section 5.

| Who | Method and path | What it does |
|---|---|---|
| Public | `POST /auth/register`, `POST /auth/login` | Create an account, get a JWT |
| Public | `GET /products`, `GET /products/{id}`, `GET /categories` | Search (`q`, `category`, `min_price`, `max_price`, `sort`, `page`, `limit`) and browse |
| Customer | `GET /me` | Own profile |
| Customer | `GET /cart`, `POST /cart/items`, `PATCH /cart/items/{id}`, `DELETE /cart/items/{id}`, `DELETE /cart` | Cart with live prices and a subtotal |
| Customer | `POST /checkout` | Create a pending order and a Stripe Checkout URL |
| Customer | `GET /orders`, `GET /orders/{id}` | Own order history (paginated) |
| Admin | `GET /admin/users` | List users |
| Admin | `GET/POST /admin/products`, `PATCH/DELETE /admin/products/{id}` | Manage products (delete = hide) |
| Admin | `GET /admin/orders?status=`, `PATCH /admin/orders/{id}` | All orders; `paid` → `shipped` |
| Stripe | `POST /webhooks/stripe` | Signed webhook: marks orders paid or releases stock |

---

## Running the tests

The tests need the `ecommerce_test` database from the setup.

```bash
uv run pytest -q                         # 158 passed
uv run ruff check app tests scripts      # lint
uv run ruff format --check app tests scripts
```

---

## Project structure

```
app/
  api/routes/      JSON API routers (auth, products, cart, orders, admin, webhooks)
  core/            config, database, security (JWT, hashing), error handling
  models/          SQLAlchemy tables
  schemas/         pydantic request, response and query models
  services/        business rules: cart, checkout, payments, orders, webhooks
  web/             HTML pages: routes, admin routes, cookie auth, Jinja2 templates
migrations/        Alembic migrations
scripts/           seed data, create an admin
tests/             pytest suite (real PostgreSQL, fake Stripe)
DESIGN.md          design document and decisions log
```

Routers stay thin: they validate input, call a service and shape the response. The services hold the rules and the transactions, which is why the shop pages and the JSON API share them.

---

## What's next

Stretch goals from the design document that I may add later:

- Refresh tokens and token revocation
- Guest carts merged into the user's cart on login
- Full-text search
- Customer emails on the admin order list
- Deployment: a Dockerfile, HTTPS (which also turns on the cookie's `Secure` flag) and CI
