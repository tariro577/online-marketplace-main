# Feature: Automated test coverage

**From build-plan:** feature 15

**Branch:** feature/automated-test-coverage

**Status:** verified

## Goal

Replace the empty `tests.py` stubs in `cart`, `orders`, and `payment` with real
Django `TestCase` coverage for the three money-path behaviors the build plan
names: cart totals, order creation from a cart, and the Stripe webhook's
order/item state transitions. Add a test settings module so the suite runs with
no Postgres, Redis, RabbitMQ, or Stripe network access, and declare the Test
command in `AGENTS.md` so tests become the gate for logic-bearing work from now
on.

## In scope

- `Puddle/django_project/settings/test.py`: a settings module that runs the
  suite with no external services and only fake secrets.
- `Puddle/cart/tests.py`: unit tests for `cart.cart.Cart`.
- `Puddle/orders/tests.py`: view tests for `orders.views.order_create`.
- `Puddle/payment/tests.py`: view tests for `payment.webhooks.stripe_webhook`,
  driven by correctly signed payloads.
- Declaring the Test command in the `AGENTS.md` Commands section, and updating
  the Testing section of `blueprint/context/coding-standards.md` so it no
  longer says the suite is empty.

## Out of scope

- Production code changes. If a test shows a real defect, stop and report it
  for `/fix`; do not change app code and do not write a test that treats the
  defect as correct behavior. Known gaps found while writing this spec are
  listed under Notes for the AI.
- Every other app's `tests.py` (`conversation`, `core`, `dashboard`,
  `favorite`, `item`, `moderation`, `notification`, `review`) stays as it is.
  The build-plan line names only these three areas.
- Unit tests for the payout internals in `payment/services.py`
  (`platform_fee`, `_freeze_payout_amounts`, transfer idempotency and adoption),
  the Connect webhook, `payment_process`, chat consumers, reviews, moderation,
  and notifications beyond what the order webhook triggers.
- Browser tests (`/browser-tests`), GitHub checks or a Verify command (`/ci`),
  coverage tooling, pytest, factory libraries, and new dependencies. Use the
  Django test runner and `unittest.mock` from the standard library.
- Any Feature 16 settings work (moving `SECRET_KEY` or other values in
  `base.py`).

## Build loop

`workflow.stepReview` is `feature` and `workflow.checkpointCommits` is
`disabled`. Build all steps in order, run the Test command after each one, and
stop once for a single review of the whole feature after the last step. No
checkpoint commits. `/complete` creates the one feature commit.

## Build steps

- [x] **1. Test settings and Test command.** Add
  `Puddle/django_project/settings/test.py` as specified under Data / contracts.
  Add the Test command to the `AGENTS.md` Commands section, replacing the
  "Testing is opt-in and not yet set up" paragraph. Replace the "no real test
  suite yet" wording in the coding-standards Testing section with a short note
  that the suite exists, where it lives, and the command to run it. Keep the
  standard's existing opt-in rule (a Test command in `AGENTS.md` is the gate
  switch). Check that the `web` image builds or is already present.
  **Done when:** the Docker Test command exits 0 (with 0 tests ran), starts
  only the one-off `web` container (no `db`, `cache`, `rabbitmq`, or `celery`),
  and needs no `.env` values.

- [x] **2. Cart total tests** in `Puddle/cart/tests.py`. Build a real request
  with `RequestFactory` and a session from `SessionMiddleware`. Create items
  with `Item.objects.create` and no image. Cover:
  - A new `Cart` stores an empty dict under `settings.CART_SESSION_ID`.
    `len(cart) == 0` and `get_total_price() == 0`.
  - `add(item, quantity=2)` gives `len == 2` and total `price * 2` as a
    `Decimal`.
  - Adding the same item again adds to its quantity. `override_quantity=True`
    sets the quantity instead.
  - Several items: the total is the sum of `price * quantity` across lines.
  - The price is snapshotted: changing and saving `Item.price` after `add`
    leaves the total unchanged.
  - A float price stays exact: an item at `19.99` with quantity 3 totals
    `Decimal("59.97")`.
  - `remove` deletes the line and marks the session modified. Removing an item
    that isn't in the cart changes nothing.
  - Iterating yields each line with the `Item` instance, a `Decimal` price, and
    `total_price == price * quantity`.
  - `clear()` removes the cart key from the session.
  **Done when:** the Test command passes with the cart tests included.

- [x] **3. Order creation tests** in `Puddle/orders/tests.py`. Use the Django
  test `Client` with `force_login`. Fill the cart by POSTing to `cart:cart_add`
  (`quantity`, `override`) so the real add path runs. Ready sellers get a
  `SellerAccount(transfers_active=True)`. Patch
  `orders.views.order_created.delay` in every test that can reach it. Cover:
  - Anonymous GET and POST to `orders:order_create` redirect to login and
    create no `Order`.
  - Valid POST with two items from two ready sellers, at different quantities:
    - exactly one `Order` exists, and its `user` is the logged-in buyer;
    - the address fields are saved, and `paid` is `False`;
    - there is one `OrderItem` per cart line, with the snapshotted price and
      the quantity;
    - `order.get_total_cost()` equals the cart total from before the POST;
    - `CART_SESSION_ID` is gone from the session, and `session["order_id"]`
      equals `order.id`;
    - the response redirects to `payment:process`;
    - `order_created.delay` was called once with `order.id`.
  - Invalid POST (a required field is missing): status 200 with form errors,
    no `Order`, the cart is unchanged, and `delay` is not called.
  - Unavailable listing: once with the item `is_removed=True`, once with the
    seller `is_active=False`, both changed after the item was added. Each POST
    redirects to `cart:cart_detail` with the "no longer available" error
    message. No `Order` is created and the cart is unchanged.
  - Unready seller: the seller's `SellerAccount.transfers_active` is set to
    `False` after the item was added. The POST redirects to `cart:cart_detail`
    with the "aren't accepting payments" message, and no `Order` is created.
  **Done when:** the Test command passes with the order tests included.

- [x] **4. Stripe webhook state-transition tests** in
  `Puddle/payment/tests.py`. Add a small module-level helper that builds a
  `checkout.session.completed` event JSON and the matching `Stripe-Signature`
  header from `settings.STRIPE_WEBHOOK_SECRET` (format under Data /
  contracts). POST it to `payment:stripe-webhook` with
  `content_type="application/json"` and `HTTP_STRIPE_SIGNATURE`. Patch
  `payment.webhooks.create_order_payouts` in every test that reaches it, so no
  test makes a Stripe network call. Fixture: one buyer, two sellers, and one
  unpaid order with one item from each seller. Cover:
  - Paid session:
    - response 200;
    - the order is `paid=True` and `stripe_id` is the event's `payment_intent`;
    - every ordered item is `is_sold=True`;
    - an unrelated item stays unsold;
    - one `order_paid` notification exists for the buyer and one `item_sold`
      notification for each seller;
    - `create_order_payouts` was called once with the order.
  - Redelivery of the same paid event to an already-paid order: 200, the state
    is unchanged, the notification count is unchanged, and
    `create_order_payouts` is called again (the retry path).
  - Payouts incomplete (`create_order_payouts` returns `False`): 500, and the
    order is still paid and its items still sold.
  - `notification.services.notify_order_paid` raises: 200, and the order is
    still paid and its items still sold.
  - `client_reference_id` for an order that doesn't exist: 404, and no item
    changes.
  - Session with `payment_status` `"unpaid"`, and an event of another type
    (`payment_intent.succeeded`): both return 200 and change nothing.
  - A wrong signature (signed with another secret), and a signed body that
    isn't valid JSON: both return 400 and change nothing.
  **Done when:** the full Test command passes, and no test needs network
  access or a running Redis, RabbitMQ, or Postgres.

## Files / areas

- New: `Puddle/django_project/settings/test.py`
- Replaced stubs: `Puddle/cart/tests.py`, `Puddle/orders/tests.py`,
  `Puddle/payment/tests.py`
- Docs: `AGENTS.md` (Commands), `blueprint/context/coding-standards.md`
  (Testing)
- Read-only references: `Puddle/cart/cart.py`, `Puddle/cart/views.py`,
  `Puddle/cart/forms.py`, `Puddle/orders/views.py`, `Puddle/orders/models.py`,
  `Puddle/orders/forms.py`, `Puddle/payment/webhooks.py`,
  `Puddle/payment/models.py`, `Puddle/notification/services.py`,
  `Puddle/item/models.py`, `Puddle/django_project/settings/base.py`,
  `Puddle/django_project/celery.py`

## Data / contracts

**Test settings (`django_project/settings/test.py`):**

- Before `from .base import *`, call `os.environ.setdefault` for the five
  values `base.py` reads with no default: `SECRET_KEY`,
  `STRIPE_PUBLISHABLE_KEY`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, and
  `STRIPE_CONNECT_WEBHOOK_SECRET`. That way, importing the module needs no
  `.env`.
- After the import, assign the four `STRIPE_*` settings to fixed fake values,
  so a real key in the shell can never reach a test. The secret key contains
  `_test_`, for example `sk_test_fake`, and the webhook secrets start with
  `whsec_`.
- `DATABASES`: SQLite. The test runner uses an in-memory test database.
- `CACHES`: `django.core.cache.backends.locmem.LocMemCache`.
- `CHANNEL_LAYERS`: `channels.layers.InMemoryChannelLayer`.
- `CELERY_TASK_ALWAYS_EAGER = True`, as a safety net so an unpatched `.delay`
  never opens a broker connection.
- `PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]`, for
  speed only.
- Nothing in `local.py`, `prod.py`, or `base.py` changes. Production never
  imports this module.

**Test command (record in `AGENTS.md` Commands exactly as run):**

- Test (Docker, the supported path; no local Python env exists today):
  `docker-compose run --rm --no-deps -e DJANGO_SETTINGS_MODULE=django_project.settings.test -w /code/Puddle web python manage.py test`
- Test (local virtualenv, if one is set up):
  `cd Puddle && DJANGO_SETTINGS_MODULE=django_project.settings.test python manage.py test`

**Webhook signature (matches Stripe's v1 scheme):**

- `payload` is the exact UTF-8 JSON bytes POSTed.
- `t` is `int(time.time())`, which is within Stripe's default 300-second
  tolerance.
- Header: `t=<t>,v1=<hex HMAC-SHA256 of f"{t}.{payload}" keyed by STRIPE_WEBHOOK_SECRET>`.
- Event body:
  `{"id": "evt_test_…", "object": "event", "type": "checkout.session.completed", "data": {"object": {"object": "checkout.session", "mode": "payment", "payment_status": "paid", "client_reference_id": "<order id as string>", "payment_intent": "pi_test_…"}}}`.

**Behaviors the tests pin (all current code; none change):**

- `Cart.get_total_price()` returns the sum of `Decimal(price) * quantity`. The
  price is a string snapshot taken at add time.
- `order_create` takes the buyer from `request.user` only. It clears the cart,
  stores `order_id` in the session, queues `order_created`, and redirects to
  `payment:process`.
- `Order.paid` and `Item.is_sold` are written only by the webhook (locked
  shape).
- Notifications fire only on the unpaid-to-paid transition.
- Payouts run on every paid delivery. A payout failure returns 500 without
  rolling back the paid and sold state.

## Testing

This feature is the test suite. Each step's gate is the Docker Test command
above, and Step 4's gate is the full run. No Verify command or Browser tests
command exists, so neither is run. The tests are deterministic apart from the
signature timestamp, which stays well inside Stripe's tolerance. Every Stripe
and Celery side effect is patched or eager, and no test touches the network,
Redis, RabbitMQ, or Postgres. Don't claim Postgres-specific behavior: the suite
runs on SQLite.

## Notes for the AI

- Match the existing style: function-level imports only where the code under
  test already uses them, double quotes, no new helpers outside the test
  modules, and short docstrings or names that state the behavior.
- Patch targets: `orders.views.order_created.delay`,
  `payment.webhooks.create_order_payouts`, and
  `notification.services.notify_order_paid`. The webhook imports that last one
  inside the function, so patch it at the source module.
- `SESSION_COOKIE_SECURE = True` doesn't stop the test `Client` from sending
  the session cookie. If the cart-add POST doesn't persist, check this before
  changing anything.
- `Item.price` is a `FloatField`. The cart snapshots `str(item.price)`, so use
  prices that are exact as short decimal strings.
- Known defects found while writing this spec. Don't assert them as correct,
  don't fix them here, and list them in the review handoff for `/fix`:
  1. `stripe_webhook` reads `request.META["HTTP_STRIPE_SIGNATURE"]`, so a
     request with no signature header raises `KeyError` and returns 500. The
     Connect webhook returns 400 for the same request.
  2. `order_create` accepts a valid POST with an empty cart and creates an
     `Order` with no items, then redirects to payment.
  3. `Cart.__iter__` makes a shallow copy, so it writes the `Item` instance and
     a `Decimal` price into the session's own dicts. That's harmless today,
     because no current request both iterates and saves the cart. It would
     break JSON session serialization if one did.
  4. `order_create` iterates the cart and reads `entry["item"]`, so a cart line
     whose `Item` row was deleted raises `KeyError`.
- The webhook's "item not found → 404" branch can't be reached, because
  `OrderItem.product` is `CASCADE`. Don't contrive a test for it.
