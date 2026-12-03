# E-Commerce API — Design

Reference document for this project. When a decision changes, edit the section it belongs to and add a row to the [Decisions log](#13-decisions-log) at the bottom.

---

## 1. Goal and scope

Build a REST API for an online shop first, then a simple frontend on top of it.

**In scope (v1)**

- Users can sign up and log in (JWT).
- Users can view, search and filter products.
- Users can add products to a cart, change quantities and remove them.
- Users can check out and pay through Stripe.
- Users can see their past orders.
- An admin can add and edit products, set prices, manage stock and manage orders.

**Out of scope for v1 (stretch goals)**

- Guest carts (cart kept in localStorage, merged into the user's cart on login).
- Refresh tokens, logout and token revocation.
- Full-text search.
- Image upload (store an image URL for now).
- Multiple currencies, taxes, shipping costs and discount codes.

---

## 2. Architecture

```
  e-commerce app  ── HTTPS + JWT ──▶  Backend API  ──▶  PostgreSQL
  (browser)       ◀──────────────────  (1 service)  ◀──
       │                               │       ▲
       │ (2) user pays on              │ (1)   │ (3) POST /webhooks/stripe
       │     Stripe's hosted page      │       │     signed by Stripe, no JWT
       ▼                               ▼       │
  ┌──────────────────────────────────────────────────────────┐
  │                          Stripe                          │
  └──────────────────────────────────────────────────────────┘

  (1) The API creates a Checkout Session and gets back a payment URL.
  (2) The browser is redirected to that URL and the user pays on Stripe's page.
  (3) Stripe tells the API the result. This is the only proof of payment.
```

- There is one backend service. The admin panel uses the same API; admin routes are protected by a role check, not by a separate service.
- Card numbers never reach our server. Stripe's hosted page collects them.
- The webhook route has no JWT. It is authenticated by verifying Stripe's signature.
- The database holds users, products, carts, **orders** and order items. Orders are the piece the original sketch was missing: a payment belongs to an order, not to a cart.

### Code layers

| Layer | In this stack | Responsibility |
|---|---|---|
| routers | FastAPI `APIRouter` path functions | Map URL + method to a function, declare dependencies, call a service, return a response schema. No business logic. |
| schemas | pydantic models | Shape and validate request bodies, query parameters and responses. Response schemas decide which fields leave the API (never `password_hash`). |
| dependencies | FastAPI `Depends(...)` | `get_db` (one database session per request), `get_current_user`, `require_admin`. |
| services | plain Python functions or classes | Business rules: cart math, checkout, stock, order status. Database transactions live here. |
| models | SQLAlchemy 2 classes | Tables and relationships. Queries live in services, or in small repository modules if services grow large. |
| integrations/stripe | wrapper module around the `stripe` package | Services call this wrapper, never the SDK directly. |
| error handling | FastAPI exception handlers | Turn domain errors (for example `OutOfStock`) into the standard error response. |

This split lets the checkout logic be tested without HTTP and lets Stripe be replaced with a fake in tests.

---

## 3. Data model

### Rules

1. **Money is stored as integer cents.** `$19.99` is stored as `1999`. Never use floating-point numbers for money.
2. **Use a relational database (PostgreSQL).** Checkout needs transactions and atomic stock updates.
3. **Products that have been ordered are never hard-deleted.** Deleting a product sets `is_active = false`.
4. **Order items copy the product name and unit price at purchase time.** If the admin changes a price later, past orders do not change.
5. **Cart items do not store a price.** The cart always shows the current price from the product.
6. **Let the database enforce invariants** with `NOT NULL`, `UNIQUE`, `CHECK` and foreign keys, not only application code.

### Logical schema

This is the logical model, not executable SQL. Write the real tables yourself as migrations, one build step at a time (see [section 10](#10-build-order)).

```
users
  id              primary key
  email           text, unique, not null      -- lowercase before saving
  password_hash   text, not null              -- bcrypt or argon2, never the plain password
  role            'customer' | 'admin', default 'customer'
  created_at      timestamp

categories                                    -- optional, used for filtering
  id              primary key
  name            text, unique
  slug            text, unique

products
  id              primary key
  name            text, not null
  description     text
  price_cents     integer, not null, check >= 0
  currency        char(3), default 'usd'
  stock           integer, not null, check >= 0   -- the database itself blocks overselling
  category_id     foreign key -> categories, nullable
  image_url       text, nullable
  is_active       boolean, default true
  created_at, updated_at

carts
  id              primary key
  user_id         foreign key -> users, unique   -- one cart per user
  updated_at

cart_items
  id              primary key
  cart_id         foreign key -> carts, on delete cascade
  product_id      foreign key -> products
  quantity        integer, not null, check > 0
  unique (cart_id, product_id)                   -- adding the same product again increases quantity

orders
  id                 primary key
  user_id            foreign key -> users
  status             'pending' | 'paid' | 'cancelled' | 'shipped' | 'refunded'
  total_cents        integer, not null
  currency           char(3)
  stripe_session_id  text, unique, nullable
  created_at
  paid_at            timestamp, nullable

order_items
  id                 primary key
  order_id           foreign key -> orders, on delete cascade
  product_id         foreign key -> products
  product_name       text       -- snapshot at purchase time
  unit_price_cents   integer    -- snapshot at purchase time
  quantity           integer

processed_webhook_events       -- makes webhook handling idempotent
  stripe_event_id    primary key
  processed_at       timestamp
```

### Relationships

```
users 1 ── 1 carts 1 ── N cart_items N ── 1 products
users 1 ── N orders 1 ── N order_items N ── 1 products
products N ── 1 categories
```

### A separate payments table?

Not needed for v1. `orders.stripe_session_id` plus `orders.status` is enough, and Stripe keeps the payment details. Add a `payments` table (order_id, Stripe IDs, amount, status, timestamps) only if one order needs several payment attempts or partial refunds.

---

## 4. Authentication and authorization

**Register — `POST /auth/register`**

1. Validate the body: a well-formed email and a password of at least 8 characters.
2. Lowercase the email and hash the password with bcrypt or argon2.
3. Insert the user and return `201`. If the email already exists, return `409`.
4. Ignore any `role` field in the body. Accepting it would let anyone register as an admin (a mass-assignment hole).

**Login — `POST /auth/login`**

1. Find the user by email and compare the password against the stored hash.
2. On success, sign a JWT and return `{ "access_token": "..." }`.
3. On failure, return `401` with the **same message** whether the email or the password was wrong. This stops attackers from discovering which emails are registered.

**Token**

- Payload: `{ sub: <user id>, role, iat, exp }`.
- Short expiry (15–60 minutes). Read the signing secret from an environment variable; make it long and random.
- The server never trusts the `role` claim for authorization. `get_current_user` loads the user from the database on every request and `require_admin` checks that row, so a demoted or deleted user loses access at once, at the cost of one small query per request. The claim is only a convenience for the frontend (for example, to show admin links). Refresh tokens are a stretch goal.

**Route guards (FastAPI dependencies)**

- `get_current_user`: read `Authorization: Bearer <token>`, verify the signature and expiry with PyJWT, load the user from the database and return it. Raise `401` if the token is missing or invalid, or if the user no longer exists.
- `require_admin`: depends on `get_current_user` and raises `403` if that user's role is not `admin`.
- A route opts in by declaring the dependency, for example `user: User = Depends(get_current_user)`.
- `401` means "we don't know who you are". `403` means "we know who you are, and you are not allowed".

**First admin**

Create it with a seed script or a CLI command, never through the public register endpoint.

---

## 5. API endpoints

### Public

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/register` | Create an account. |
| POST | `/auth/login` | Returns an access token. |
| GET | `/products` | Search, filter, sort, paginate (see section 6). Active products only. |
| GET | `/products/:id` | `404` if the product does not exist or is inactive. |
| GET | `/categories` | List categories. |

### Customer (requires JWT)

| Method | Path | Notes |
|---|---|---|
| GET | `/me` | The current user's profile. |
| GET | `/cart` | Items with current prices and a computed subtotal. |
| POST | `/cart/items` | Body `{ product_id, quantity }`. Insert the item, or add to its quantity if already in the cart. |
| PATCH | `/cart/items/:productId` | Body `{ quantity }`. Set the quantity; `0` removes the item. |
| DELETE | `/cart/items/:productId` | Remove one product from the cart. |
| DELETE | `/cart` | Empty the cart. |
| POST | `/checkout` | Creates an order and a Stripe Checkout Session. Returns `{ order_id, checkout_url }`. |
| GET | `/orders` | The current user's orders only. |
| GET | `/orders/:id` | Return `404` if the order belongs to another user. |

### Admin (requires JWT with role `admin`)

| Method | Path | Notes |
|---|---|---|
| GET | `/admin/users` | List all users. Added in step 2 so the admin guard has a route to protect. |
| GET | `/admin/products` | List all products, including inactive ones (so they can be found and reactivated). Added in step 3. |
| POST | `/admin/products` | Create a product. |
| PATCH | `/admin/products/:id` | Change name, description, price, stock, category or active flag. |
| DELETE | `/admin/products/:id` | Soft delete: sets `is_active = false`. |
| GET | `/admin/orders?status=` | List all orders, optionally filtered by status. |
| PATCH | `/admin/orders/:id` | Change status, for example `paid` → `shipped`. |

### Stripe

| Method | Path | Notes |
|---|---|---|
| POST | `/webhooks/stripe` | No JWT. Verified with Stripe's signature over the **raw** request body. |

---

## 6. Product search

Example request:

```
GET /products?q=shirt&category=men&min_price=1000&max_price=5000&sort=price_asc&page=2&limit=20
```

- **v1:** match `q` against the name (and optionally the description) with `ILIKE '%' || $1 || '%'`. Always pass user input as query parameters; never build SQL by concatenating strings.
- **Sorting:** accept only whitelisted values (`price_asc`, `price_desc`, `newest`, `name`) and map each to a column. Never put the raw `sort` value into `ORDER BY`, because that allows SQL injection.
- **Pagination:** default `limit` 20, maximum 100.
- **Response shape:** `{ "data": [...], "page": 2, "limit": 20, "total": 134 }`.
- **v2 (stretch):** PostgreSQL full-text search (`tsvector` column with a GIN index) or a trigram index.

---

## 7. Cart rules

- **Adding:** the product must exist and be active, and the quantity must be at least 1. If the requested quantity is more than the current stock, return `409`. This check is a courtesy; the binding stock check happens at checkout.
- **Creation:** create the user's cart on the first add, if it does not exist yet.
- **Viewing:** `GET /cart` computes the subtotal from current prices and flags items that are now inactive or exceed stock, so the frontend can warn the user.
- **Login required:** v1 has no guest carts.

---

## 8. Checkout and payment (Stripe)

### Why Stripe Checkout

Stripe Checkout is a payment page hosted by Stripe. Our server never handles card data, which keeps the integration small and keeps us out of most PCI requirements. Use test-mode API keys throughout development.

### `POST /checkout`

1. Begin a database transaction.
2. Load the user's cart. If it is empty, roll back and return `400`.
3. For each cart item, reserve stock with one atomic statement:
   ```
   UPDATE products
   SET stock = stock - $quantity
   WHERE id = $product_id AND stock >= $quantity AND is_active
   ```
   If the statement changes 0 rows, roll back and return `409` naming the product that is out of stock. Because the check and the decrement happen in one statement, two users racing for the last unit cannot both succeed.
4. Insert an order with status `pending` and its order items, copying each product's current name and price. Compute `total_cents` on the server from these database prices. The client sends nothing except the request to check out.
5. Commit the transaction.
6. **After the commit**, call Stripe to create a Checkout Session with:
   - `line_items` built from the order items,
   - `metadata.order_id` set to the order's ID,
   - `expires_at` set to 30 minutes from now,
   - `success_url` and `cancel_url` pointing back to the frontend.

   The Stripe call happens outside the transaction so no database locks are held during a network request.
7. If the Stripe call fails, compensate: set the order to `cancelled` and restore the reserved stock.
8. Save `stripe_session_id` on the order and return `{ checkout_url }`. The frontend redirects the browser to it.

### `POST /webhooks/stripe`

1. Verify the signature using the **raw** request body and the webhook secret (`whsec_...`): read `await request.body()` and the `Stripe-Signature` header, then call `stripe.Webhook.construct_event(...)`. Do not declare a pydantic body parameter on this route; parsing and re-serializing the JSON changes the bytes, and the signature check fails. The route is `async def` because it awaits the body, so hand the (synchronous) database work to `fastapi.concurrency.run_in_threadpool` to avoid blocking the event loop.
2. If the event ID is already in `processed_webhook_events`, return `200` and stop. Stripe retries deliveries, so the same event can arrive more than once.
3. On `checkout.session.completed` with `payment_status === 'paid'`, in one transaction:
   - `UPDATE orders SET status = 'paid', paid_at = now() WHERE id = <metadata.order_id> AND status = 'pending'`
   - empty the user's cart,
   - record the event ID.
4. On `checkout.session.expired`, in one transaction: set the order from `pending` to `cancelled`, restore the reserved stock and record the event ID.
5. Return `200` quickly. Do slow work (such as sending emails) afterwards.

### Rules

- **The success redirect does not mean the order is paid.** The user can close the tab, or open the success URL by hand. Only the webhook changes an order to `paid`.
- **The cart is emptied by the webhook, not at checkout.** If the user cancels on Stripe's page, their cart is still there.
- **Status changes are conditional** (`WHERE status = 'pending'`), so a repeated or late event cannot move an order backwards.

### Order status

```
pending ──(webhook: paid)──▶ paid ──(admin)──▶ shipped
   │                           │
   │                           └──(refund)──▶ refunded
   │
   └──(session expired / Stripe error / cancelled)──▶ cancelled   (stock restored)
```

Enforce these transitions in the order service and reject any other change.

### Local testing

- Install the Stripe CLI and run `stripe listen --events checkout.session.completed,checkout.session.expired --forward-to localhost:<port>/webhooks/stripe` (the current CLI requires `--events`). It prints the webhook signing secret to put in `STRIPE_WEBHOOK_SECRET`.
- Test card: `4242 4242 4242 4242`, any future expiry date, any CVC.
- `stripe trigger checkout.session.completed` sends a test event.

---

## 9. Cross-cutting concerns

- **Validation:** a pydantic model for every request body and query; FastAPI rejects invalid input with `422` before the route runs. Use `model_config = ConfigDict(extra="forbid")` to reject unknown fields.
- **Errors:** a single response format, for example `{ "error": { "code": "OUT_OF_STOCK", "message": "..." } }`, produced by FastAPI exception handlers. Override the `RequestValidationError` handler too, so `422` responses use the same format. Never return stack traces in production.
- **Configuration:** read everything through one pydantic-settings `Settings` class, so the app refuses to start if a variable is missing. Variables: `DATABASE_URL`, `JWT_SECRET`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `CLIENT_URL`, `PORT`. Keep `.env` out of version control (`.gitignore`) and commit a `.env.example` with placeholder values.
- **Database changes:** always through a migrations tool. Never edit the database by hand.
- **Seed script:** creates the first admin and about 20 sample products.
- **Rate limiting:** at least on `POST /auth/login`.
- **Tests, in priority order:**
  1. Checkout service: the stock race, price snapshots, idempotent webhook handling, expiry restoring stock.
  2. Auth middleware: missing, invalid and expired tokens; customer hitting an admin route.
  3. Cart: adding the same product twice, setting quantity to 0, inactive products.

---

## 10. Build order

Finish each step and check it in Postman (or the auto-generated API docs) before starting the next. Each step adds only the tables it needs.

- [x] **0. Setup.** Choose the stack (section 11). Run PostgreSQL locally (for example in Docker). Create `.env`, `.env.example` and `.gitignore`.
  *Done when:* the database is reachable with the `DATABASE_URL` from `.env`.
- [x] **1. Skeleton.** Server, config loading, database connection, migrations tool, central error handler, `GET /health`.
  *Done when:* `GET /health` returns `200` and confirms the database connection.
- [x] **2. Users and auth.** `users` table, register, login, `authenticate`, `requireAdmin`, `GET /me`, admin seed.
  *Done when:* register returns `201` (duplicate email `409`); login returns a token (bad credentials `401`); `/me` returns `200` with the token and `401` without; a customer token on an admin route returns `403`.
- [x] **3. Products.** `categories` and `products` tables, admin create/update/soft-delete, public list and detail, seed products.
  *Done when:* the admin can create, edit and deactivate products; deactivated products disappear from public endpoints.
- [x] **4. Search.** Text search, category and price filters, whitelisted sort, pagination.
  *Done when:* each query parameter changes the results as expected, an unknown `sort` value is rejected, and `limit` is capped.
- [x] **5. Cart.** `carts` and `cart_items` tables and all cart endpoints.
  *Done when:* adding the same product twice increases its quantity, quantity `0` removes it, and the subtotal follows price changes.
- [x] **6. Orders without Stripe.** `orders` and `order_items` tables, `POST /checkout` reserving stock, and a temporary development-only route that marks an order paid.
  *Done when:* checkout creates an order with snapshot prices, stock goes down, an out-of-stock item returns `409` without changing anything, and two simultaneous checkouts for the last unit result in exactly one order.
- [x] **7. Stripe.** Replace the temporary route: create the Checkout Session, handle `checkout.session.completed` and `checkout.session.expired`, store processed event IDs.
  *Done when:* paying with the test card marks the order `paid` and empties the cart; an expired session cancels the order and restores stock; replaying the same event changes nothing.
- [x] **8. Order history and admin orders.** `GET /orders`, `GET /orders/:id`, admin order list and status changes.
  *Done when:* users see only their own orders and the admin can move a paid order to `shipped` but not back to `pending`.
- [x] **9. Frontend.** Server-rendered Jinja2 pages served by the same FastAPI app (or a small single-page app): product list and search, product page, cart, checkout redirect, order history, and admin forms that call `/admin/*`.
  *Done when:* a full purchase works end to end in the browser.

---

## 11. Stack

| Job | Tool | Notes |
|---|---|---|
| Language and runtime | Python 3.14 | Pinned in `.python-version`. |
| Packages and virtual environment | uv | `uv add <package>`, `uv run <command>`. Dependencies in `pyproject.toml`, exact versions in `uv.lock`; commit both. |
| Web framework | FastAPI | Install as `fastapi[standard]`. Interactive API docs at `/docs`. |
| Server | Uvicorn | Started through the FastAPI CLI: `fastapi dev` (auto-reload) and `fastapi run` (production). |
| Database | PostgreSQL 17 | Runs in Docker Compose (`compose.yaml`). |
| Database driver | psycopg 3 | URL scheme `postgresql+psycopg://`. |
| ORM | SQLAlchemy 2 (sync) | Typed models with `Mapped[...]`; `select()` / `update()` style queries. |
| Migrations | Alembic | One migration per build step; always read the autogenerated script before applying it. |
| Validation | pydantic | Comes with FastAPI. |
| Settings | pydantic-settings | Reads `.env`; the app refuses to start if a variable is missing. |
| Password hashing | pwdlib[argon2] | Argon2id. |
| JWT | PyJWT | HS256, signed with `JWT_SECRET`. |
| Payments | stripe | Official SDK, test mode. |
| Tests | pytest + FastAPI `TestClient` | |
| Lint and format | Ruff | `ruff check` and `ruff format`. |
| Templates (step 9) | Jinja2 | |

---

## 12. Open questions

Answer these before or while building; record the answers in the decisions log.

1. The admin changes a product's price while it sits in a user's cart. What does the user pay, and what does the cart show?
2. The user clicks "Check out" twice. Do two pending orders reserve the stock twice? How do you prevent it? (Ideas: return the existing live session, or expire it with `stripe.checkout.sessions.expire` before creating a new one.)
3. The admin deactivates a product that is in someone's cart. What happens at `GET /cart` and at checkout?
4. A refund is issued from the Stripe dashboard. How does the database find out? (Hint: the `charge.refunded` webhook event.)

---

## 13. Decisions log

| Date | Decision | Reason |
|---|---|---|
| 2026-11-17 | Store money as integer cents. | Avoid floating-point rounding errors. |
| 2026-11-17 | Snapshot product name and price into order items. | Past orders must not change when products change. |
| 2026-11-17 | Reserve stock at checkout; release it when the session expires. | Prevent overselling without refunds. |
| 2026-11-17 | Use Stripe Checkout (hosted page). | No card data on our server; smaller integration. |
| 2026-11-17 | Only the webhook marks orders paid. | The success redirect can be skipped or faked. |
| 2026-11-17 | Admin is a role on the same API, not a separate service. | Simpler; one auth system. |
| 2026-11-17 | PostgreSQL in Docker Compose, port bound to `127.0.0.1`, named volume. | Reproducible setup in the repo; not reachable from the network; data survives container removal. |
| 2026-11-17 | Python 3.14 with FastAPI. | The language I know best; validation, dependency injection and API docs are built in. |
| 2026-11-17 | SQLAlchemy 2 + Alembic rather than SQLModel. | Industry standard; atomic conditional updates, row locks and `CHECK` constraints are first-class. SQLModel is a thin layer on top of SQLAlchemy. |
| 2026-11-17 | Uvicorn through the FastAPI CLI rather than Granian. | Default and best documented; server speed is not the bottleneck (the database and Stripe are). |
| 2026-11-17 | Authorization checks the user's role in the database, not the token's `role` claim. | A demoted admin loses access immediately. |
| 2026-11-23 | Login takes a JSON body; the API docs' Authorize button uses `HTTPBearer` (paste the token). | Matches the JSON API in section 5; no form-encoded OAuth2 login needed. |
| 2026-11-23 | `role` is a string column with a `CHECK` constraint, not a PostgreSQL enum type. | Changing an enum type needs extra migration steps; a `CHECK` is one line. |
| 2026-11-23 | Duplicate emails are caught by the `UNIQUE` constraint (`IntegrityError` → `409`), not by looking the email up first. | Race-safe: two simultaneous sign-ups with one email cannot both succeed. |
| 2026-11-23 | Tests use a separate `ecommerce_test` database, and each test runs in a transaction that is rolled back. | Tests never touch development data and never see each other's rows. |
| 2026-11-23 | Validation caps every number that reaches an `INTEGER` column: ids ≤ 2,147,483,647, `price_cents` ≤ 100,000,000 ($1,000,000), `stock` ≤ 1,000,000. | A larger value crashes the query with "integer out of range" (a `500`); the cap turns it into a `422`. |
| 2026-11-23 | `PATCH /admin/products/:id` changes only the fields sent. `null` clears a nullable field (`category_id`, `image_url`) and is a `422` for any other field. | Partial updates without accidentally wiping `NOT NULL` columns. |
| 2026-11-23 | An inactive product returns the same `404` as a product that does not exist. An unknown `category_id` in a product body is a `422`. | Customers cannot tell hidden products from missing ones; a bad reference is a problem with the request body. |
| 2026-11-23 | v1 sells in one currency: `currency` is always `usd` and the API cannot set it. Categories are created by the seed script only. | A cart total across currencies would be meaningless; no admin category screens needed yet. |
| 2026-11-23 | In step 3, `GET /products` returns a plain list. Step 4 wraps it in `{ data, page, limit, total }`. | Keep step 3 small; pagination belongs with search. |
| 2026-11-25 | Cart: an unknown or inactive `product_id` in `POST /cart/items` is a `422`; a quantity above the stock (counting what is already in the cart) is a `409 OUT_OF_STOCK`; `PATCH`/`DELETE` of a product not in the cart is a `404`. | Same rules as product bodies. The cart's stock check is a courtesy; checkout is the binding check. |
| 2026-11-25 | Every cart endpoint returns the whole cart (`200`). `GET /cart` never creates a cart row; the first add does, in one upsert. | One round trip for the frontend; reads never write; a double-click cannot create two carts or two lines. |
| 2026-11-25 | Open question 1: the cart always shows the current price; the customer pays the price at checkout, copied into the order (step 6). | DESIGN rule 5: cart items store no price. |
| 2026-11-25 | Open question 3: a deactivated product stays in the cart, flagged `unavailable` and counted in the subtotal; checkout refuses it (step 6). | The user sees why and can remove it. |
| 2026-11-25 | Step 6: `POST /checkout` returns the new order (`201`); step 7 adds the Stripe `checkout_url`. An empty cart is a `400 EMPTY_CART`. An item that is short or inactive is a `409 OUT_OF_STOCK` naming its `product_id`, and the whole checkout is refused with nothing changed. | No partial orders: one transaction, all or nothing. |
| 2026-11-25 | Stock is reserved with one `UPDATE … WHERE stock >= quantity AND is_active RETURNING name, price_cents` per item, in product id order. The order copies the name and price from that same row. | Race-safe without explicit locks; a fixed lock order prevents deadlocks; the copied price is the one at reservation. |
| 2026-11-25 | Temporary `POST /dev/orders/:id/pay` (owner only) stands in for Stripe. Off unless `ENABLE_DEV_ROUTES=true`; when off it answers like a missing URL. It calls `mark_order_paid`, which the step 7 webhook reuses. | Test the paid path before Stripe exists; off by default so it cannot leak into production. |
| 2026-11-25 | `orders.stripe_session_id` is added in step 7. `orders.user_id` has no `ON DELETE CASCADE`. | Each step adds only what it uses; orders are financial records. |
| 2026-11-25 | Open question 3 (checkout part): checkout refuses a deactivated product with `409 OUT_OF_STOCK`. | Matches the cart's `unavailable` flag. |
| 2026-11-26 | Step 7: `POST /checkout` returns `201 { order_id, checkout_url }`. If Stripe fails, it returns `502 PAYMENT_PROVIDER_ERROR`, cancels the order and restores its stock; the cart is kept. | `order_id` for the step 9 success page; no stock is held for an order nobody can pay. |
| 2026-11-26 | Checkout Sessions: cards only (`allowed_payment_method_types`), a 31-minute expiry, `metadata.order_id`. Stripe is called after the checkout commit. | Cards are paid at once (no async payment events); Stripe's minimum is 30 minutes, plus a margin; the webhook finds the order; no row locks during a network call. |
| 2026-11-26 | Webhook: the raw body is verified with `STRIPE_WEBHOOK_SECRET` (otherwise `400 INVALID_SIGNATURE`). The event id goes into `processed_webhook_events` with `ON CONFLICT DO NOTHING`, in the same transaction as the order change. Other event types, sessions without an `order_id` and unpaid sessions get `200` and change nothing. | Idempotent and race-safe; any non-2xx answer makes Stripe retry for days. |
| 2026-11-26 | Open question 2: each checkout creates its own pending order; an unpaid one expires after 31 minutes and its stock comes back. Expiring the previous session at once is a stretch goal. | Simple; the frontend disables the button while waiting. |
| 2026-11-26 | The temporary dev pay route and `ENABLE_DEV_ROUTES` are removed. | Only the webhook marks orders paid. |
| 2026-11-27 | Step 8: `GET /orders` and `GET /admin/orders` return `{ data, page, limit, total }` (default 20, max 100), newest first, with items. `/admin/orders` adds `?status=` (unknown value `422`) and shows `user_id` and `stripe_session_id`. Another user's order is a `404`. | Same paging as products; the admin can find the payment in Stripe; nobody can probe order ids. |
| 2026-11-27 | `PATCH /admin/orders/:id` allows only `paid` → `shipped` (table `ADMIN_TRANSITIONS`); anything else is `409 INVALID_STATUS_TRANSITION` with `{ from, to }`. The row is locked (`SELECT … FOR UPDATE`) during the change. | Cancelling a pending order would leave its Stripe page payable; `refunded` must come from Stripe (open question 4). The lock stops concurrent changes from overwriting each other. |
| 2026-11-27 | No `shipped_at` column; `updated_at` records the change. | No migration needed; add it when the frontend shows a shipping date. |
| 2026-11-30 | Step 9b: admin pages under `/shop/admin` (orders with status filter and "Mark shipped"; product list including hidden ones; one form for new and edit). They call the same services as `/admin/*`. A visitor gets a `303` to the login, a customer an HTML `403`. | `/admin/*` is the API; forms cannot send an `Authorization` header; `?next=` already accepts `/shop…`. |
| 2026-11-30 | The admin types prices in dollars (`19.99`); the page converts them to cents with integer math (at most 2 decimals, 9 whole digits). The edit form sends every field: an empty category or image clears it, an unticked "Shown in the shop" hides the product. | Floats lose cents (`int(19.99 * 100)` is 1998). An unticked checkbox sends nothing, so "missing" must mean "hidden". |