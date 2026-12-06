# Feature: Seller payouts (Stripe Connect)

**From build-plan:** feature 13

**Branch:** feature/seller-payouts-stripe-connect

**Status:** verified

## Goal

Make the transaction-fee model real. A seller connects a Stripe Express
account. A buyer still pays once through the existing Checkout Session. After
Stripe confirms payment, the webhook transfers each seller's share of the order
to that seller's connected account. AliZon keeps a 10% platform fee. Sellers who
have not finished onboarding cannot be bought from.

## In scope

- Stripe Connect **Express** onboarding for sellers: start, resume, refresh an
  expired link, sync status on return, and open the Express dashboard.
- Keeping a seller's Connect status in sync through a Connect webhook
  (`account.updated`).
- **Purchase gate:** an item can be bought only when its seller's connected
  account can receive transfers. This is enforced on the item page, on add to
  cart, on order creation, and on payment.
- **Separate charges and transfers:** one Checkout Session per order (as
  today), tagged with a `transfer_group`. The `checkout.session.completed`
  webhook creates one Stripe Transfer per seller in the order.
- **Fee rule:** 10% of each seller's item subtotal, computed in integer cents
  and rounded half-up. The seller receives the subtotal minus the fee. Stripe
  processing fees are paid from the platform balance, not from the seller's
  share.
- A persisted payout record per (order, seller), used for idempotency, retries,
  and admin visibility.
- The seller's "sold items" view shows the gross amount, fee, net payout, and
  payout status for each order.
- Admin registration for the new models.

## Out of scope

- Refunds, disputes, and transfer reversals.
- Backfilling payouts for orders paid before this feature ships.
- Non-US sellers and currencies other than USD. Checkout is hardcoded to `usd`.
  Express accounts are created with `country="US"`.
- Holding payouts for sellers who have not onboarded. Purchase is blocked
  instead.
- Payout notifications: no in-app or email notice when a transfer happens.
- Fixing pre-existing unrelated issues: the `HTTP_STRIPE_SIGNATURE` KeyError in
  the existing webhook, adding sold or own items to the cart, and
  `SECRET_KEY` handling. Use `/fix` for these.
- Automated tests. No test command exists; that is build-plan item 15.

## Build loop

`workflow.stepReview` is `feature`. Implement all build steps in order, keeping
the app working after each one. Run each step's `Done when` checks, then present
one review packet for the whole feature. `workflow.checkpointCommits` is
`disabled`, so there are no step commits. `/complete` creates the single
feature commit.

This feature moves money. With `qualityGates.regular.independentReview:
when-sensitive`, independent review is selected before `/complete`.

## Build steps

- [x] **1. Data model, settings, and env.**
  - Add `SellerAccount` and `SellerPayout` to `Puddle/payment/models.py` (see
    Data / contracts).
  - Create the migration `payment/0001_initial` and register both models in
    `Puddle/payment/admin.py`. Make `SellerPayout` read-only except `status`.
  - In `django_project/settings/base.py`, add `PLATFORM_FEE_PERCENT = 10` and
    `STRIPE_CONNECT_WEBHOOK_SECRET = config("STRIPE_CONNECT_WEBHOOK_SECRET")`.
  - Add the key to `.env.example` with a comment. With the stripe-cli it equals
    the CLI's `whsec_`. In production it is the Connect endpoint's own secret.
  - Run `git ls-files .env` to check whether `.env` is tracked. Add a
    placeholder to the local `.env` either way, so the dev server still boots.
  - In `docker-compose.yml`, add
    `--forward-connect-to web:8000/payment/webhook/connect/` to the
    `stripe-cli` command.
  - **Done when:** `python manage.py migrate` and `python manage.py check`
    succeed with the local settings, `makemigrations --check --dry-run` reports
    no changes, and both models appear in `/admin/`.

- [x] **2. Seller onboarding.**
  - Add Stripe helpers to a new `Puddle/payment/services.py`:
    - `get_or_create_seller_account(user)`: Express account, `transfers`
      capability requested, `metadata.user_id`, idempotency key
      `connect-account-<user_id>`.
    - `create_onboarding_link(request, seller_account)`.
    - `sync_seller_account(seller_account, stripe_account)`.
  - Add `@login_required` function views to `Puddle/payment/views.py`, with
    routes in `Puddle/payment/urls.py`. See Data / contracts for the routes.
  - On `/dashboard/`, add a "Payouts" card to
    `dashboard/templates/dashboard/index.html`. Pass the user's
    `SellerAccount` (or `None`) from `dashboard.views.index`. Don't put it in
    the cached `items` value. Card states:
    - **Not connected:** "Connect Stripe to get paid" (POST form).
    - **Pending:** "Finish Stripe setup" (same POST).
    - **Active:** "Payouts active" and an "Open Stripe dashboard" POST button.
  - Before relying on message display, confirm the base template renders
    Django `messages`. If it doesn't, add the render in the base layout.
  - **Done when:** In Stripe test mode, a seller with no account clicks Connect,
    completes Stripe-hosted onboarding with test data, returns to
    `/dashboard/`, and sees "Payouts active". A second Connect click reuses the
    same `acct_` and does not create a new one. An expired link goes through
    `/payment/connect/refresh/` to a fresh link. Logged-out users are
    redirected to login. Every route reads only `request.user`'s own record.

- [x] **3. Connect webhook.**
  - Add `stripe_connect_webhook` to `Puddle/payment/webhooks.py`. It has
    `@csrf_exempt` and verifies the signature against
    `STRIPE_CONNECT_WEBHOOK_SECRET`. A missing signature header returns 400
    (read it with `.get`), as do an invalid payload and a bad signature.
  - On `account.updated`, look up `SellerAccount` by the event's account id
    and call `sync_seller_account`. For an unknown account id, log a warning
    and return 200. Ignore every other event type and return 200.
  - **Done when:** With the stripe-cli forwarding Connect events, changing the
    test account (or running `stripe trigger account.updated` against it)
    updates the stored flags. A request with a bad signature returns 400 and
    changes nothing.

- [x] **4. Purchase gate.**
  - Add `can_accept_payments(user)` to `payment/services.py`. It returns
    `True` only when the user's `SellerAccount` has `transfers_active=True`.
  - `item.views.detail` passes `seller_can_accept_payments`. In
    `item/templates/item/detail.html`, a non-owner whose seller is not ready
    sees "This seller isn't accepting payments yet" in place of the Add to Cart
    form. Contact Seller and Favorite stay available.
  - `cart.views.cart_add` refuses a not-ready seller's item. It shows an error
    message, redirects to the item detail page, and leaves the cart unchanged.
  - `orders.views.order_create` re-checks every cart item on POST. If any
    seller is not ready, it does not create the order. It redirects to
    `/cart/` with a message naming the blocked items, and the cart is kept.
  - `payment.views.payment_process` re-checks on POST before creating the
    session. If any seller in the order is not ready, it re-renders
    `payment/process.html` with an error and creates no session.
  - **Done when:** For a seller with no account or with transfers inactive, a
    buyer sees the notice on the item page. A forged POST to
    `/cart/add/<id>/` is refused. A cart containing that item cannot become an
    order, and an existing unpaid order containing it cannot reach Stripe.
    Items from an active seller still go through checkout.

- [x] **5. Split payment into transfers.**
  - In `payment_process`, add
    `"payment_intent_data": {"transfer_group": "order_<order.id>"}` to the
    session data.
  - Add `create_order_payouts(order)` to `payment/services.py`:
    1. Group `order.items` by `product.created_by`.
    2. For each seller, compute gross, fee, and net in cents (see Data /
       contracts).
    3. Run `get_or_create` on `SellerPayout(order, seller)`. Skip the seller if
       the payout is already `paid`.
    4. Get the charge id once per order with
       `stripe.PaymentIntent.retrieve(order.stripe_id).latest_charge`.
    5. Call `stripe.Transfer.create(amount=net, currency="usd",
       destination=<acct>, transfer_group=..., source_transaction=<charge>,
       metadata={order_id, seller_id}, idempotency_key=
       "payout-order-<order_id>-seller-<seller_id>")`.
    6. On success, set `paid` and `stripe_transfer_id`. On `stripe.StripeError`,
       set `failed` and `error_code`, and log the ids.
    7. If net is 0, mark the payout `paid` without a transfer.
    8. Return whether every payout is `paid`.
  - In `stripe_webhook`, after the existing paid, sold, and notification block,
    call `create_order_payouts(order)` for every paid
    `checkout.session.completed` event, not only the unpaid-to-paid
    transition. If it reports a failure, return HTTP 500 so Stripe redelivers
    the event. Paid, sold, and notification handling are already idempotent on
    redelivery.
  - **Done when:** In test mode, a cart with items from two active sellers
    checks out once. The webhook creates two `SellerPayout` rows, each with the
    correct gross, fee, and net. The connected accounts receive transfers
    linked to the charge (visible in the Stripe dashboard).
    `stripe events resend <evt>` creates no duplicate transfer or payout row.
    A seller whose transfers capability is disabled after checkout produces a
    `failed` payout and a 500 response. A later resend, once the account is
    fixed, pays it.

- [x] **6. Seller payout visibility.**
  - `dashboard.views.sold_items` prefetches the request user's
    `SellerPayout` rows for each order.
  - `dashboard/templates/dashboard/sold_items.html` shows the gross, platform
    fee (10%), and net payout as dollar amounts, plus a status label for each
    order:
    - "Paid out"
    - "Payout pending"
    - "Payout failed, we're looking into it"
    - "—" for orders paid before this feature
  - **Done when:** The seller from step 5 sees their own figures only. The other
    seller's payout is not visible. The amounts match the Stripe transfer.

- [x] **7. Repair independent-review findings F-18, F-20, F-21, F-22.**
  - **F-18:** before creating any transfer, `create_order_payouts` lists the
    order's existing transfers once (`stripe.Transfer.list(transfer_group=...)`).
    If one already has a matching `metadata.seller_id`, it adopts that transfer
    (`paid`, its `tr_` id) and creates nothing. This guard does not expire, unlike the
    24-hour idempotency key. `APIConnectionError` and `APIError`
    are stored as `failed` with `error_code="unknown_outcome"`, so admins can tell
    them apart from definite declines.
  - **F-20:** `stripe_connect_webhook` uses `account.updated` only as a
    trigger. It calls `stripe.Account.retrieve(<acct>)` and syncs from the
    response, never from the event payload. A `StripeError` on retrieve returns
    500 so Stripe redelivers.
  - **F-21:** payout amounts are frozen when the row is created and never
    recomputed. Every unpaid `SellerPayout` row for the order is processed with
    its stored amounts, including rows for sellers no longer on the order. The
    function returns `True` only when every row for the order is `paid`.
    `item.views.delete` refuses to delete an item that appears on any order,
    paid or unpaid, with an error message (user decision, 2026-10-23).
  - **F-22:** remove the three section-divider comments in `services.py`.
  - **Done when:** `check` and `makemigrations --check` pass, and a scratch
    probe shows all of the following:
    - an existing transfer is adopted, not duplicated
    - a connection error is recorded as `unknown_outcome`
    - an out-of-order Connect event can't overwrite fresh state
    - after a seller's item is deleted, a retry still retries the failed row and returns `False`
    - deleting an ordered item is refused

- [x] **8. Repair independent-review findings F-23 and F-24.**
  - **F-23:** the existing-transfer guard from step 7 adopts a listed
    transfer only when its `metadata.seller_id`, `destination` (the seller's
    stored `acct_`), `amount` (the frozen net), and `metadata.order_id` all
    match. A transfer that matches `seller_id` but fails any of the other
    checks marks the payout `failed` with `error_code="transfer_mismatch"` for
    admin review. No new transfer is created for it. Deployment-scoped id
    namespacing is out of scope.
  - **F-24:** split `create_order_payouts` into small helpers with no change
    in behavior:
    - freezing amounts
    - lazily loading the order's Stripe state (existing transfers, charge id)
    - paying one payout

    The per-row `transaction.atomic()` and `select_for_update()` stay in
    `create_order_payouts`.
  - **Done when:** `check` and `makemigrations --check` pass. A scratch probe
    shows that:
    - a fully matching transfer is adopted
    - a transfer with the same seller id but a different destination, amount,
      or order is not adopted, creates nothing, and is recorded as
      `transfer_mismatch`
    - every step 5 and step 7 payout behavior still passes

- [x] **9. Repair live-test findings F-19 and F-26.**
  - **F-19:** add `SellerPayout.attempt` (`PositiveIntegerField(default=0)`,
    read-only in admin) through migration `payment/0002`. The transfer
    idempotency key becomes `payout-order-<o>-seller-<s>-attempt-<n>`. `attempt`
    is incremented only after a definite Stripe failure, meaning any
    `StripeError` other than `APIConnectionError` or `APIError`. The next
    delivery therefore makes a fresh attempt instead of getting the cached
    error back. Unknown outcomes, `no_connected_account`, and
    `transfer_mismatch` keep the same attempt. The existing-transfer guard from
    steps 7 and 8 remains the double-pay guard across attempts.
  - **F-26:** in `docker-compose.yml`, give `nginx` the network alias
    `alizon.com`. `stripe-cli` forwards with `--skip-verify --forward-to
    https://alizon.com/payment/webhook/ --forward-connect-to
    https://alizon.com/payment/webhook/connect/`. This supersedes the
    `web:8000` targets from step 1, where nothing listens.
  - **Done when:** `check` passes and `makemigrations --check` shows no
    changes after `0002`. A scratch probe shows that:
    - a definite failure increments `attempt` and the retry uses the next key
    - an unknown outcome keeps the key
    - every step 5, 7 and 8 behavior still passes

    The live Docker stack, started with the committed `docker-compose.yml`
    (plus only the local TLS mount), delivers a signed Connect event with 200.

## Files / areas

- `Puddle/payment/models.py`, `admin.py`, `migrations/0001_initial.py` (new
  migration)
- `Puddle/payment/services.py` (new): Connect helpers, purchase gate, and fee
  and payout logic
- `Puddle/payment/views.py`, `urls.py`, `webhooks.py`
- `Puddle/payment/templates/payment/process.html`: blocked-order error
- `Puddle/dashboard/views.py`, `templates/dashboard/index.html`,
  `templates/dashboard/sold_items.html`
- `Puddle/item/views.py` (`detail`, `delete`), `item/templates/item/detail.html`
- `Puddle/cart/views.py` (`cart_add`)
- `Puddle/orders/views.py` (`order_create`)
- `Puddle/django_project/settings/base.py`, `.env.example`, local `.env`,
  `docker-compose.yml`
- Base layout template: only if `messages` are not rendered yet (step 2)

## Data / contracts

**`SellerAccount`** (`payment` app)

| Field | Definition |
| --- | --- |
| `user` | OneToOne → `AUTH_USER_MODEL`, `related_name="seller_account"`, `CASCADE` |
| `stripe_account_id` | `CharField(max_length=255, unique=True)`, the `acct_…` id. Never accepted from request input. |
| `transfers_active` | `BooleanField(default=False)`, `account.capabilities.transfers == "active"`. This is the purchase gate. |
| `payouts_enabled` | `BooleanField(default=False)`, from `account.payouts_enabled`. Display only. |
| `details_submitted` | `BooleanField(default=False)`, from `account.details_submitted`. Separates "Finish setup" from "Not connected". |
| `created`, `updated` | `auto_now_add`, `auto_now` |

Status shown on the dashboard:

- **Active:** `transfers_active`.
- **Pending:** a record exists but `transfers_active` is false.
- **Not connected:** no record.

**`SellerPayout`** (`payment` app)

| Field | Definition |
| --- | --- |
| `order` | FK → `orders.Order`, `related_name="payouts"`, `CASCADE` |
| `seller` | FK → `AUTH_USER_MODEL`, `related_name="payouts"`, `PROTECT`, so money records survive user deletion attempts |
| `stripe_account_id` | `CharField(max_length=255)`, snapshot of the destination at transfer time |
| `gross_amount`, `fee_amount`, `amount` | `PositiveIntegerField`, USD cents. `amount` = net = gross − fee. |
| `currency` | `CharField(max_length=3, default="usd")` |
| `status` | choices `pending` / `paid` / `failed`, default `pending` |
| `stripe_transfer_id` | `CharField(max_length=255, blank=True)`, the `tr_…` id |
| `error_code` | `CharField(max_length=100, blank=True)`, Stripe's error `code` only, never the raw message or payload |
| `created`, `updated` | `auto_now_add`, `auto_now` |

`SellerPayout` has `UniqueConstraint(fields=["order", "seller"],
name="unique_payout_per_order_seller")`.

**Money**

- Line cents: `int(order_item.price * 100)` × `quantity`. `price` is a
  2-decimal `Decimal`, so this is exact and matches how `payment_process`
  already builds `unit_amount`.
- Gross: the sum of one seller's line cents in the order.
- Fee: `(gross * settings.PLATFORM_FEE_PERCENT + 50) // 100`, which is integer
  half-up rounding.
- Net: `gross - fee`.
- Each seller's gross must add up exactly to the Checkout total.

**Routes** (namespace `payment`)

| Method and path | Name | Behaviour |
| --- | --- | --- |
| POST `/payment/connect/` | `connect_start` | `@login_required`, CSRF. Gets or creates the account, then redirects 303 to a new `account_onboarding` AccountLink. |
| GET `/payment/connect/refresh/` | `connect_refresh` | `@login_required`. The AccountLink `refresh_url`. Redirects to a new link, or to `/dashboard/` if the user has no account. |
| GET `/payment/connect/return/` | `connect_return` | `@login_required`. The AccountLink `return_url`. Retrieves the account, syncs it, shows a success or "still pending" message, and redirects to `/dashboard/`. Returning does not mean onboarding is complete. |
| POST `/payment/connect/dashboard/` | `connect_dashboard` | `@login_required`, CSRF. Redirects 303 to `stripe.Account.create_login_link(acct).url`. Only for an active account, otherwise redirects to `/dashboard/`. |
| POST `/payment/webhook/connect/` | `stripe-connect-webhook` | `@csrf_exempt`, signature-verified. Handles `account.updated` only. |

**Stripe**

- Checkout Session gains `payment_intent_data.transfer_group = "order_<id>"`.
- `client_reference_id`, line items, and success and cancel URLs are
  unchanged.
- Transfers use `source_transaction`, so a transfer is funded from that charge
  even while its funds are pending.

## Testing

- No test command is declared in `AGENTS.md`, so there are no automated tests
  in this feature (build-plan item 15).
- Checks to run: `python manage.py check`,
  `python manage.py makemigrations --check --dry-run`, and `migrate`. Use
  `DJANGO_SETTINGS_MODULE=django_project.settings.local`.
- Manual Stripe test-mode run, following each step's `Done when`. This needs
  real `sk_test_`/`whsec_` keys. The committed `.env` holds placeholders, so
  this evidence exists only if the implementer actually runs it with keys.
  Report honestly if it was not run.
- Check the fee arithmetic by hand for at least these gross values:
  - 1 → fee 0
  - 5 → fee 1 (half-up)
  - 1999 → fee 200
  - 2500 → fee 250

## Notes for the AI

- **Trusted actor:** every Connect view acts only on `request.user`'s own
  `SellerAccount`. The seller for a payout comes from
  `OrderItem.product.created_by`, never from session or request data. The
  destination comes from that seller's stored `stripe_account_id`.
- **Double payment:** the Stripe idempotency key
  `payout-order-<order_id>-seller-<seller_id>` is the guard against paying
  twice, and the `(order, seller)` unique constraint guards the row. Never
  generate the key from a timestamp or random value.
- **Lock unchanged:** the overview lock still holds. The `checkout.session.completed`
  webhook is the only writer of `Order.paid` and `Item.is_sold`, and it is now
  the only creator of transfers. Keep paid and sold state committed before
  payouts run. A payout failure must never roll back or block paid or sold
  state, or the notification.
- **Stripe API:**
  - The pinned version is `STRIPE_API_VERSION = "2024-04-10"` (stripe 11.4.1).
    Use `PaymentIntent.latest_charge`; do not use `charges.data`.
  - If onboarding for a US Express account with only `transfers` requested is
    refused, request `card_payments` as well. Keep gating on
    `capabilities.transfers`, and record the change in the review packet.
- **Logging:** use `logging.getLogger(__name__)` as `webhooks.py` does. Log
  ids only: order, seller, `acct_`, `tr_`, `evt_`. Never log payloads, emails,
  or Stripe error messages.
- **Templates:** render amounts as dollars (cents / 100, 2 places). Keep the
  existing Tailwind teal-card style and the community-friendly copy.
- **Keep current code:** `PLATFORM_FEE_PERCENT` is a business constant in
  `base.py`, not an env secret. Function-based views only, as the codebase
  uses today.
- **Plan follow-up:** after `/complete`, the fee TODO in `project-plan.md` §6
  and in the overview's Open questions is resolved as 10% of each seller's
  subtotal. Offer that plan edit for approval and re-run `/overview`. Don't edit
  the user-owned plan from this feature.

## Implementation notes

- **303 redirects:** Django's `redirect(url, code=303)` ignores `code` and sends
  302. The new `connect_start` and `connect_dashboard` routes therefore return
  `HttpResponseRedirect(url, status=303)`. The existing `payment_process`
  redirect is unchanged and still sends 302 (out of scope).
- **Payout row lock:** `create_order_payouts` re-reads each payout with
  `select_for_update` and re-checks `paid` before transferring. A concurrent
  redelivery therefore cannot overwrite an in-flight result.
- **Missing destination:** a seller with no `SellerAccount` at payout time gets
  a `failed` payout with `error_code="no_connected_account"`. The response is
  500, as for any other payout failure.
- **Verification:** `check`, `makemigrations --check --dry-run`, and `migrate`
  pass with local settings. A scratch script (not committed) ran 63 assertions
  with Stripe API calls mocked and real webhook HMAC signatures, all passing.
  No live Stripe test-mode run was done: there are no real keys and Docker was
  not running.
- **Step 7 repair verification:** `check` and `makemigrations --check` pass.
  A new scratch script (not committed) ran 44 assertions with Stripe mocked
  and real webhook HMAC signatures, all passing. It covered the regression
  paths above plus each repaired finding. F-19 is still unverified and needs a
  live Stripe test-mode run.
- **Step 8 repair verification:** `check` and `makemigrations --check` pass.
  The scratch probe (not committed; Stripe mocked; real HMAC signatures) now
  runs 47 assertions, all passing, including three F-23 mismatch cases
  (destination, amount, order). Every function in `services.py` is under 50
  lines.
- **Live Stripe test mode (2026-10-23)**, Docker stack, sandbox `acct_1QDnmw…`:
  - **Onboarding:** two sellers onboarded through Stripe-hosted Express
    onboarding. A US Express account with only `transfers` was accepted. The
    return page showed "Payouts active", and the Express dashboard opened.
  - **Connect webhook:** every signed `account.updated` returned 200.
  - **Checkout:** one $44.99 checkout across both sellers produced two real
    transfers (1799 and 2250 cents) with `source_transaction` = the charge, in
    `transfer_group=order_15`.
  - **Resend:** `stripe events resend` created no duplicate.
  - **Sold items:** each seller saw only their own figures.
  - **F-19:** confirmed live (`idempotent-replayed: true` on a retried 400).
  - **F-26:** found live (webhooks to `web:8000` never arrive).
  - **Step 5 disable-transfers scenario:** cannot be produced. Stripe does not
    let a platform unrequest `transfers` on an Express account.
- **Step 9 repair verification:** `check` and `makemigrations --check` pass.
  The scratch probe passes all 50 assertions. Live: migration `0002` was
  applied in Docker. With the committed compose routing, a real Connect event
  was delivered and returned 200.

## Findings

### 13/F-18 [P2] closed - An unknown-outcome transfer error is stored as a definite failure, and the only double-pay guard after that is a 24-hour idempotency key

**File:** Puddle/payment/services.py:172-196 (Transfer.create and `except stripe.StripeError`)
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** `except stripe.StripeError` treats every error the same way.
That includes `APIConnectionError`, timeouts, and `APIError` (5xx), where Stripe
may already have created the transfer. The row becomes `failed` with
`error_code="stripe_error"`, and the seller sees "Payout failed". A scratch probe
that raised `APIConnectionError` confirmed this. On the next delivery, the only
thing that stops a second transfer is the idempotency key
`payout-order-<order>-seller-<seller>`. Stripe keeps idempotency keys for only
24 hours. Webhook redelivery runs for up to 3 days, `stripe events resend` can
run at any time, and the spec makes `status` hand-editable in admin. A retry
that comes after the key expires (for example, an endpoint outage longer than
24 hours, or an admin resetting a row and resending) creates a second real
transfer. Because the sellers' net shares add up to only about 90% of the
charge, `source_transaction` does not cap a duplicate for one seller. The spec
calls this key "the guard against paying twice", but it only guards for 24
hours.
**Suggested fix:** Before creating a transfer for a row that is not `pending`
(or for every row, which is cheap), call
`stripe.Transfer.list(transfer_group="order_<id>")` and adopt an existing
transfer whose `metadata.seller_id` matches. Mark it `paid` and record its
`tr_` id instead of creating a new one. You could also store
connection and 5xx errors with a distinct code such as `unknown_outcome` so
admins can tell them apart from definite declines.
**Resolution:** Fixed in /implement step 7 (2026-10-23). `create_order_payouts` lists the order's transfers once (`Transfer.list(transfer_group=...)`) and adopts a transfer whose `metadata.seller_id` matches instead of creating one. This guard does not expire. `APIConnectionError` and `APIError` are now stored as `error_code="unknown_outcome"`. Scratch probe: a connection error is recorded as `unknown_outcome`, and the next delivery adopts the existing `tr_` with no `Transfer.create` call.
Re-examined 2026-10-23 by /audit independent (target `cd06866`), left `fixed`,
not closed. The original defect is gone. `services.py:160-167` lists the
order's transfers before any create, and `services.py:187-193` stores
`APIConnectionError`/`APIError` as `unknown_outcome`. A probe confirmed both.
The repair introduced F-23, though: the adoption guard trusts any listed
transfer whose `metadata.seller_id` matches. Close this entry together with
F-23.
Closed 2026-10-23 by /audit independent (target `ab88ad9`). `services.py:152-161`
lists the order's transfers once per call, before any create.
`services.py:203-207` stores `APIConnectionError`/`APIError` as
`unknown_outcome`. F-23 is closed in this pass, so the guard now verifies
what it adopts. A scratch probe confirmed that a connection error is
recorded as `unknown_outcome`, and that the next delivery adopted both listed
transfers with no `Transfer.create` call. No new defect from this repair
(the one-transfer-per-seller map is recorded separately as F-25).

### 13/F-20 [P2] closed - The Connect webhook applies `account.updated` payloads in arrival order, so a late or redelivered older event overwrites newer purchase-gate state

**File:** Puddle/payment/webhooks.py:122-134; Puddle/payment/services.py:60-73
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** Stripe does not guarantee event order, and a failed delivery
can be retried hours later. The handler copies `data.object` straight onto
`SellerAccount` with no timestamp or version check. A scratch probe delivered a
signed "transfers active" event and then an older signed "transfers inactive"
event, and `transfers_active` ended up `False`. The reverse case is worse. A
stale "active" event that arrives after the capability was disabled reopens the
purchase gate. Buyers are then charged for a seller who cannot receive a
transfer, and the order lands in the failed-payout path. `transfers_active` is
the purchase gate, so this state needs to be current.
**Suggested fix:** In the handler, use the event only as a trigger. Call
`stripe.Account.retrieve(account_id)` and sync from that response, as
`connect_return` already does. Alternatively, store the last applied
`event.created` and ignore older events.
**Resolution:** Fixed in /implement step 7 (2026-10-23). `stripe_connect_webhook` uses the event only as a trigger and syncs from `stripe.Account.retrieve(<acct>)`. A `StripeError` on retrieve returns 500. Scratch probe: stale "active" and stale "inactive" payloads both leave the freshly retrieved state in place.
Closed 2026-10-23 by /audit independent (target `cd06866`).
`webhooks.py:122-145` reads only the account id from the signed event. It
returns 200 for an unknown account before any Stripe call, syncs from
`stripe.Account.retrieve`, and returns 500 on a `StripeError`. A probe sent a
signed payload claiming `transfers: active` while retrieve returned
`inactive`, and the stored gate stayed closed. A retrieve error returned 500.
No new defect found.

### 13/F-21 [P2] closed - The payout retry recomputes amounts from deletable order lines and ignores unpaid rows for sellers no longer in the order

**File:** Puddle/payment/services.py:112-123, :148-154, :206; Puddle/item/views.py:165-167; Puddle/orders/models.py:55-59 (`OrderItem.product` CASCADE)
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** `create_order_payouts` rebuilds each seller's gross from
the order's current `OrderItem` rows on every delivery. It overwrites the
stored amounts on any row that is not `paid`, and `all_paid` covers only the
sellers it can still find. A seller can delete a sold item (`item.views.delete`
has no `is_sold` guard), and that deletion cascades to the `OrderItem`. A
scratch probe ran a two-seller order where seller 2's transfer failed, deleted
seller 2's item, and ran the retry. The retry returned `True`, so the webhook
would answer 200 and Stripe would stop retrying, while seller 2's row stayed
`failed`. This breaks the contract "Return whether every payout is `paid`". The
same happens if the item is deleted while the buyer is on Checkout and before
the webhook first runs. No payout row is created, the buyer has paid, the
platform keeps the seller's share, and nothing records it. If only some of a
seller's lines are deleted, the retry sends a different amount under the same
idempotency key. Stripe rejects that within 24 hours and accepts a smaller
transfer after that.
**Suggested fix:** Freeze amounts on first creation. Do not reassign
`gross_amount`, `fee_amount`, or `amount` for an existing row, and compute
`all_paid` over every `SellerPayout` row for the order. Separately, block
deletion of sold items or items on paid orders, or switch `OrderItem.product`
to `PROTECT`/`SET_NULL` with a stored seller id. That second change may belong
in a `/fix`.
**Resolution:** Fixed in /implement step 7 (2026-10-23). Amounts are frozen at row creation. Every unpaid row for the order is retried with its stored amounts, and the return value covers every row for the order. `item.views.delete` refuses items that appear on any order (user decision). Scratch probe: after a failed seller's line was deleted, the webhook still returned 500, then paid the stored 4 cents. A changed line price did not change the retry amount, and deleting an ordered item was refused.
Closed 2026-10-23 by /audit independent (target `cd06866`).
`services.py:111-121` writes amounts only through `get_or_create` defaults.
`services.py:129` retries every unpaid row for the order, and
`services.py:211` returns `True` only when no row for the order is unpaid.
`item/views.py:169-174` refuses deletion when `order_items` exist. A probe
confirmed that a failed row is retried with its stored amount, that redelivery
makes no Stripe calls, and that deleting an ordered item is refused. No new
defect found.

### 13/F-22 [P3] closed - New `services.py` uses banner section dividers that the coding standards forbid

**File:** Puddle/payment/services.py:18, :76, :95
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** `coding-standards.md` (Comments) says: "No banner/header
blocks, section dividers". `# --- Connect onboarding ---`, `# --- Purchase gate
---`, and `# --- Fees and payouts ---` are section dividers.
**Suggested fix:** Delete the three divider lines.
**Resolution:** Fixed in /implement step 7 (2026-10-23). Removed the three divider comments.
Closed 2026-10-23 by /audit independent (target `cd06866`). `services.py` has
no divider or banner comments. The remaining comments explain why the code
does something (idempotency, the lock, freezing amounts, the unknown outcome).

### 13/F-23 [P2] closed - The transfer adoption guard marks a payout paid from any listed transfer with a matching `seller_id`, without checking destination, amount, or order

**File:** Puddle/payment/services.py:160-167 (list and map), :202-205 (adopted id stored as `paid`)
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** The F-18 guard maps
`transfer.metadata["seller_id"] -> transfer.id` for every transfer in
`transfer_group="order_<order.id>"`. It then records the payout as `paid` with
that `tr_` id, and nothing else is checked. `transfer_group`, the seller id,
and both idempotency keys (`payout-order-...`, `connect-account-<user_id>`) are
built only from local auto-increment ids. Those ids are not unique within one
Stripe account whenever two databases share a key. The documented dev setup
does exactly that: the SQLite dev server and the Docker Postgres stack both
read the same `.env` `STRIPE_SECRET_KEY`, and each database starts at order 1
and user 1. A production restore or reset that reuses ids does the same. In
those cases, a payout is marked "Paid out" with no money moved and the
seller's share stays in the platform balance. The guard "never expires", so
this does not self-correct, and a test-mode Done-when run can report false
success. A scratch probe confirmed it: a listed transfer with the right
`seller_id` but a different `destination`, `amount=1`, and a different
`metadata.order_id` was adopted as `paid` with no `Transfer.create` call. No
production path exists while one database owns one Stripe key, so this is P2,
not a blocker. The spec's step 7 wording ("a matching `metadata.seller_id`")
is satisfied literally, so the gap is in the contract as well as the code.
**Suggested fix:** Adopt only when `transfer.destination ==
seller_account.stripe_account_id`, `transfer.amount == payout.amount`, and
`transfer.metadata.get("order_id") == str(order.id)`. If a transfer matches
`seller_id` but not those checks, mark the row `failed` with a distinct code
such as `transfer_mismatch` for admin review, and do not create a transfer. A
deployment-scoped prefix on `transfer_group` and the idempotency keys (for
example, a `STRIPE_ID_NAMESPACE` setting) would also remove the cross-database
collision. Update the step 7 spec wording to match.
**Resolution:** Fixed in /implement step 8 (2026-10-23). `_transfer_matches` now adopts a listed transfer only when `destination`, `amount`, and `metadata.order_id` all match the payout. A transfer that matches `seller_id` but fails any of those checks marks the row `failed`/`transfer_mismatch`, and no transfer is created. Deployment-scoped id namespacing was left out of scope. Scratch probe: a foreign transfer that differed only in destination, only in amount, or only in order was each refused with `transfer_mismatch`, and `Transfer.create` was not called. A fully matching transfer was still adopted.
Closed 2026-10-23 by /audit independent (target `ab88ad9`).
`services.py:215-221` (`_transfer_matches`) requires `destination`, `amount`,
and `metadata.order_id` to match, and `services.py:186-189` marks a
non-matching transfer `transfer_mismatch` and returns before any create. A
fresh scratch probe confirmed it. A foreign-destination transfer with the same
`seller_id` was refused, and no transfer to the seller was created. Fully
matching transfers were adopted. The original defect (a false `paid` with no
money moved) is gone. Separately, the map keeps only one listed transfer per
`seller_id`, so a matching transfer can be hidden behind a foreign one. That
fails safe (no false `paid`, no second transfer) and is recorded as F-25.

### 13/F-24 [P3] closed - `create_order_payouts` is a 118-line function that mixes amount freezing, Stripe lookup, transfer creation, and error classification

**File:** Puddle/payment/services.py:94-211
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** `coding-standards.md` asks to keep functions under 50
lines when possible. This one is the money path. It holds four
responsibilities (freeze per-seller amounts, lazily list existing transfers,
lazily fetch the charge, and create, classify, and persist one payout) inside
one loop with two lazily initialised locals (`existing_transfers`,
`charge_id`) and five exits per iteration. The F-18 and F-21 repairs each grew
this function in place, and F-23 sits in a part that is hard to see at this
size. It behaves correctly today (probe: 34/34), so this is cleanup.
**Suggested fix:** Extract `_freeze_payout_amounts(order)` and
`_pay_one(payout, order, transfer_group, lookup)`, where `lookup` lazily holds
the existing-transfer map and the charge id. Keep the per-row
`transaction.atomic()` and `select_for_update()` in the caller so the locking
stays easy to see. No behavior change.
**Resolution:** Fixed in /implement step 8 (2026-10-23). `create_order_payouts` (24 lines) now calls `_freeze_payout_amounts`, `_OrderStripeState` (the lazy transfer list and charge id), `_pay_one`, `_transfer_matches`, `_mark_paid`, and `_mark_failed`. Every function is under 50 lines (the longest, `_pay_one`, is 44). The per-row `atomic()` and `select_for_update()` stay in the caller. Behavior unchanged: the step 5 and step 7 probe assertions still pass.
Closed 2026-10-23 by /audit independent (target `ab88ad9`).
`create_order_payouts` (`services.py:94-115`) now only freezes amounts, loops
the locked rows, and reports the result. The per-row `transaction.atomic()` and
`select_for_update()` remain in the caller (`services.py:110-113`). The longest
helper, `_pay_one` (`services.py:171-212`), is 42 lines. A fresh probe
confirmed that the step 5 and step 7 behavior is unchanged: correct
gross/fee/net, one list and one PaymentIntent fetch per call, zero Stripe
calls on redelivery, `unknown_outcome` and adoption, and a 500 then 200
through the real webhook. No new defect from the refactor.

### 13/F-26 [P2] closed - The Docker `stripe-cli` forwards webhooks to `web:8000`, where nothing listens, so the documented Docker stack never receives any Stripe event

**File:** docker-compose.yml:82 (`stripe-cli` command); config/uwsgi/uwsgi.ini:2 (`socket=` only)
**Found:** 2026-10-23 by /implement (live Stripe test-mode run)
**Why it matters:** The `web` container runs uWSGI on the unix socket
`/code/Puddle/uwsgi_app.sock` only, with no HTTP listener on port 8000.
`stripe-cli` forwards to `web:8000/payment/webhook/`, and this feature added
`--forward-connect-to web:8000/payment/webhook/connect/` as step 1 of the spec
required. Every forwarded event therefore fails to connect. In the documented
`docker-compose up` stack, orders are never marked paid, items are never
marked sold, notifications never fire, Connect status never syncs from
webhooks, and payouts never run. The forward-to line predates this feature;
the Connect line extends the same defect. Separately, nginx cannot start
from a fresh clone until the README key/cert step runs, and that step
overwrites the tracked `Puddle/ssl/alizon.crt`.
**Suggested fix:** Forward through nginx instead: give the nginx service the
network alias `alizon.com` and use `--skip-verify --forward-to
https://alizon.com/payment/webhook/ --forward-connect-to
https://alizon.com/payment/webhook/connect/`. `alizon.com` is already in
`ALLOWED_HOSTS`. The live test used exactly this through the untracked override
`data/compose.local.yml`, and every webhook was delivered and verified.
Alternatively, add an `http-socket=:8000` listener to uWSGI. Update the spec
step 1 wording to match.
**Resolution:** Fixed in /implement step 9 (2026-10-23). `docker-compose.yml` gives nginx the network alias `alizon.com`, and `stripe-cli` now forwards with `--skip-verify` to `https://alizon.com/payment/webhook/` and `/webhook/connect/`. Verified live: with the committed compose file (the local override only mounts a TLS pair), a real `account.updated` from a Stripe test-mode `Account.modify` was forwarded by `stripe-cli` and returned 200 at `/payment/webhook/connect/`. The README TLS step that overwrites the tracked `alizon.crt` is unchanged and out of scope.
Closed 2026-10-23 by /audit independent (target `2f210d7`).
`docker-compose.yml:44-48` gives `nginx` the `alizon.com` alias on the default
network, and `docker-compose.yml:87` forwards both platform and Connect events
over HTTPS to that alias. `config/nginx/default.conf.template` serves
`alizon.com` on 443 and passes `/` to the uWSGI socket.
`settings/prod.py:10` allows `alizon.com`, and `SECURE_SSL_REDIRECT` is
satisfied because the hop is HTTPS. The `web:8000` targets are gone. No new
defect: `--skip-verify` covers only the in-network stripe-cli to nginx hop for
the self-signed certificate, and Django still verifies every payload's HMAC
signature. The live 200 for a Connect event is the implementer's evidence and
was not re-run here (no container access in the reviewer session).

## Independent review

**Status:** passed
**Target commit:** 2f210d76d89f491cb8cef6896eac1b6dc3612ebe
**Base commit:** 1748e841c064c6d8d2fc474ee1268e0afb4c1f38
**Base ref:** main
**Spec hash:** 27e877b2db4a2ab0051e99cad30f2409646c2f863a3d423e886b42cb8fa577c2
**Prepared by:** claude
**Builder model:** claude-opus-5-5
**Requested reviewer:** claude
**Requested model:** claude-opus-5-5
**Requested execution:** automatic
**Requested at:** 2026-10-23T19:49:33Z
**Workflow:** regular
**Check required:** no
**Reviewer adapter:** claude
**Reviewer model:** claude-opus-5-5
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Reviewed at:** 2026-10-23T19:59:35Z
**Scope:** current
**Lenses:** quality, security, performance, tests
**Verdict:** passed
**Check result:** not-required

### Commands

- `git rev-parse HEAD`, `git merge-base main HEAD`, `shasum -a 256 blueprint/context/current-feature.md`, `git status --porcelain`: pass (target, merge base, and spec hash match; only `review.md` differed)
- `git diff 1748e84..2f210d7` (22 files): pass
- `python manage.py check` (local settings, scratch SQLite DB): pass
- `python manage.py makemigrations --check --dry-run`: pass (no changes)
- `python manage.py migrate` (scratch DB, through `payment.0002`): pass
- Scratch probe, Stripe fully mocked, real HMAC webhook signatures, no network (not committed): pass, 23 of 23 checks matched expectations
- Project test command: unavailable (none declared)
- `/check` and live Stripe test mode: unavailable in this reviewer session (not required; no container or network access permitted)

### Evidence

- Fee rule `(gross * 10 + 50) // 100` gives 1->0, 5->1, 14->1, 15->2, 1999->200, 2500->250. Line cents match `payment_process` `unit_amount`, and the sum of seller gross equals the checkout total.
- Checkout webhook, two sellers: a payout failure returned 500 with the order still paid. The redelivery paid with 200. Transfers carried `source_transaction` (the charge), `transfer_group=order_<id>`, and keys `-attempt-0` then `-attempt-1` after a definite failure.
- A matching listed transfer was adopted with no create. An unknown outcome kept attempt 0.
- Connect webhook: a missing signature, a bad signature, or the main endpoint's secret each returned 400. A valid event synced from `Account.retrieve`, not from the payload.
- stripe-python 11.4.1 source: a 409 in-progress idempotency conflict maps to `APIError` (classified `unknown_outcome`), and 429 maps to `RateLimitError` (definite).
- Trusted actor: every Connect view reads only `request.user`'s record. The payout seller comes from `OrderItem.product.created_by` and the destination from the stored `SellerAccount`. `sold_items` prefetches only `SellerPayout(seller=request.user)`.
- Compose routing: nginx alias `alizon.com`, HTTPS forward with `--skip-verify` inside the compose network, nginx `server_name alizon.com`, `prod.ALLOWED_HOSTS` includes it.

### Findings

- F-27 [P3] open (new): lookup errors advance the transfer idempotency attempt
- F-19 [P2] left `fixed`: original defect gone; close with F-27
- F-26 [P2] closed
- No P0 or P1 finding is `open` or `fixed`

### Remaining risk

- No project test command exists, so the money path has no committed automated tests. The builder's and reviewer's probes are uncommitted scratch scripts.
- `/check` and a live Stripe test-mode run were not performed by the reviewer. Live evidence (two real transfers, resend with no duplicate, Connect 200 through the committed compose) is the implementer's report only.
- The double-pay guard across attempts relies on `Transfer.list` showing a transfer that Stripe has created. Read-after-write visibility for that list was not tested (see F-27).
- The step 5 "transfers disabled after checkout" scenario has not been produced live.
- A redelivered or late `checkout.session.completed` for an order paid before this feature, or a Checkout Session created before deploy, will create payout rows and can 500 with `no_connected_account` until Stripe stops retrying.
- Webhook latency grows with the number of sellers per order, because transfers run synchronously in the webhook while each payout row is locked. Not profiled.
