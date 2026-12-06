# Fix: link Order to the authenticated buyer

**Type:** Fix
**Status:** verified
**Branch:** fix/link-order-to-the-authenticated-buyer

## The problem

`Order` ([orders/models.py](../../Puddle/orders/models.py)) has no relationship
to `User` at all - only `first_name`/`last_name`/`email`/address fields typed
into the checkout form. Checkout is also fully anonymous: neither
`orders.views.order_create` nor `payment.views.payment_process` requires login,
and the only thing tying a browser session to an order is the transient
`request.session["order_id"]` key.

Result: there is no way to answer "which `User` bought this `Order`?" for any
order, past or future. That blocks build-plan item 9 (a buyer reviews a seller
after a completed order - needs to authorize "you were the buyer") and item 11
(a buyer-facing "my orders" view). It also breaks the project's own standard:
`@login_required` belongs on any view that reads or writes a specific user's
data (`coding-standards.md`), and checkout now writes data that must belong to
a specific user.

## The fix

- Add `Order.user`, a `ForeignKey` to `settings.AUTH_USER_MODEL`,
  `related_name="orders"`, `on_delete=models.SET_NULL`, `null=True`,
  `blank=True`. Nullable so the migration doesn't fail if any existing rows
  have no owner; `SET_NULL` because an `Order` is a financial record (already
  has a Stripe payment/id) and must survive a user account being deleted later,
  not cascade-delete with it.
- Require login for checkout: add `@login_required` to `orders.views.order_create`
  and `payment.views.payment_process` (same decorator pattern as
  `dashboard.views.index`, `item.views`, `conversation.views`).
- In `order_create`, set `order.user = request.user` before saving (via
  `form.save(commit=False)` then `.save()`), so every order created from now on
  has an owner. Do not add a `user` field to `OrderCreateForm` - it's set from
  the request, not user input.
- Add `"user"` to `OrderAdmin.list_display` in `orders/admin.py` so existing
  admin tooling shows the owner (small addition, same file already being
  migrated).

Must not break: the existing checkout flow for a logged-in user (cart -> create
order -> Stripe redirect -> webhook marks paid), the Stripe webhook itself
(`payment/webhooks.py`, untouched), or any current `Order`/`OrderItem` field.
Anonymous users lose the ability to check out and are redirected to
`/login/?next=...` instead - this is the intended behavior change, not a
regression, since a completed order must have a known buyer.

## Build steps

- [x] 1. Add `Order.user`, generate and apply the migration, add
      `@login_required` to `order_create` and `payment_process`, set
      `order.user = request.user` in `order_create`, and add `user` to
      `OrderAdmin.list_display`.
      **Done when:** `makemigrations`/`migrate` run clean; logged-in checkout
      (cart -> `/orders/create/` -> Stripe test checkout -> webhook) still
      completes and the resulting `Order.user` is the logged-in user (verified
      via `python manage.py shell` or the admin); visiting `/orders/create/`
      or `/payment/process/` while logged out redirects to `/login/`.

## Verify

1. Log in, add an item to the cart, submit `/orders/create/`, complete a Stripe
   test-mode checkout. Confirm the created `Order` has `user` set to the
   logged-in account (Django admin `Order` list or shell).
2. Log out, add an item to the cart (cart stays session-based, no login
   needed), then visit `/orders/create/` directly - confirm it redirects to
   `/login/?next=/orders/create/` instead of creating an order.
3. Directly hitting `/payment/process/` while logged out redirects to login the
   same way.

Ran in this session: `manage.py check` (clean, via the running Docker Compose
`web` container) and a scripted flow through the real views (Django test
`Client`, no mocks) confirming anonymous `GET /orders/create/` and
`/payment/process/` redirect to `/login/?next=...`, and a logged-in checkout
with a populated cart creates an `Order` with `user` set to that account and
its `OrderItem`s attached. Test fixtures cleaned up afterward. No `Verify`
command is declared in this project yet.

## Independent review

**Status:** passed
**Target commit:** cf2fe4c4ee4092492458205044177c9245a4f585
**Base commit:** 539113ddd3934bed620b16284b2c7c911617b722
**Base ref:** main
**Spec hash:** 5aeacf6b606818e404ea4ba6f6674256b6f0c7a24e12832b66b0411e295e12fd
**Prepared by:** claude
**Builder model:** claude-sonnet-5
**Requested reviewer:** claude
**Requested model:** claude-opus-5
**Requested execution:** automatic
**Requested at:** 2026-09-08T11:31:48Z
**Workflow:** regular
**Check required:** no
**Reviewer adapter:** claude
**Reviewer model:** claude-opus-5
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Reviewed at:** 2026-09-08T11:36:14Z
**Scope:** current
**Lenses:** quality, security, performance, tests
**Verdict:** passed
**Check result:** not-required

### Commands

- `git rev-parse HEAD`: pass (matches Target commit)
- `git merge-base main HEAD`: pass (matches Base commit)
- `shasum -a 256 blueprint/context/current-feature.md`: pass (matches Spec hash)
- `git status --porcelain`: pass (only `blueprint/context/review.md` differs, a permitted path)
- `git diff 539113d..cf2fe4c`: pass (full delta reviewed)
- lint / typecheck / format: unavailable (none configured in `AGENTS.md`)
- test suite: unavailable (testing is opt-in and not set up; every `tests.py` is an empty stub)
- `Verify`: unavailable (no `Verify` command defined; `/ci` not run for this project)
- `manage.py makemigrations --check --dry-run`: unavailable (no virtualenv present, Django not importable from the ambient interpreter)

### Evidence

- Delta is 5 product files: `Puddle/orders/models.py`, `Puddle/orders/migrations/0003_order_user.py`, `Puddle/orders/views.py`, `Puddle/orders/admin.py`, `Puddle/payment/views.py`, plus the spec.
- Spec conformance confirmed line by line: `Order.user` is a `ForeignKey` to `settings.AUTH_USER_MODEL` with `related_name="orders"`, `on_delete=SET_NULL`, `null=True`, `blank=True` (`orders/models.py:7-13`); `@login_required` on `order_create` (`orders/views.py:12`) and `payment_process` (`payment/views.py:15`); `order.user = request.user` via `form.save(commit=False)` (`orders/views.py:18-20`); `"user"` added to `OrderAdmin.list_display` (`orders/admin.py:16`).
- No client-controlled ownership: `OrderCreateForm.Meta.fields` (`orders/forms.py:26-33`) lists only the six billing fields, so `user` cannot be mass-assigned from POST data. It is set from `request.user` alone.
- Migration `0003_order_user.py` correctly declares `swappable_dependency(settings.AUTH_USER_MODEL)` and depends on `orders.0002_order_stripe_id`, the current leaf. The field is nullable with no default, so the `AddField` applies to existing rows without a data migration. No custom `AUTH_USER_MODEL` is set, so this resolves to `auth.User`.
- `related_name="orders"` is unique across the project (`rg 'related_name="orders"'` returns only `orders/models.py:9`), so no reverse-accessor clash on the user model.
- Every `Order` read/write site was enumerated (`rg "Order"` excluding migrations): `payment/views.py:18`, `payment/webhooks.py:36`, `orders/tasks.py:13`. The webhook is authenticated by Stripe signature verification before any state change (`payment/webhooks.py:20-30`) and needs no user context; `orders/tasks.py` is called with an id the view just created. `payment_completed` and `payment_canceled` render static templates and read no order data, so leaving them unauthenticated is correct.
- Login gating is complete for the two entry points that create or price an order, and matches the decorator pattern already used in `dashboard/views.py:9`, `item/views.py:107,133,144`, and `conversation/views.py:9,50,70`.
- The redirect target resolves: `LOGIN_URL = "/login/"` (`django_project/settings/base.py:155`) is backed by a real route, `core/urls.py` `path("login/", ...)`. Anonymous checkout lands on `/login/?next=...` as the spec intends rather than a 404.
- Anonymous carts survive the new gate: the cart is session-based (`cart/cart.py`) and `cart_add`/`cart_detail` stay unauthenticated, while Django's `login()` cycles rather than flushes a session that carried no prior `SESSION_KEY`, so items added before logging in are still there after the redirect.
- `SET_NULL`/`null=True` was traced for ownerless-order risk: nothing today branches on `Order.user`, and the only consumer is the admin list column, so a null owner currently renders as a dash and cannot be mistaken for an authorization pass. The nullable column becomes load-bearing only when build-plan items 9 and 11 read it, which is the right time to require a non-null owner.
- `OrderAdmin.list_display` gaining a related field does not introduce an admin N+1: Django's changelist auto-applies `select_related()` when `list_display` holds a related field and `list_select_related` is left at its default.
- Session lifecycle traced for `request.session["order_id"]` (`rg "order_id"`): written only at `orders/views.py:35`, read only at `payment/views.py:17`, never deleted. This is the basis of F-02 and F-03.

### Findings

- F-02 [P2] open - `payment_process` resolves the Order without scoping it to `request.user` (`Puddle/payment/views.py:18`)
- F-03 [P1] unverified - `/payment/process/` can be replayed for an already-paid order; pre-existing, Stripe-side outcome not exercisable from this review
- F-04 [P2] open - empty cart produces an owned but itemless Order, then a 500 at Stripe (`Puddle/orders/views.py:15-38`)
- F-05 [P3] open - payment summary loads each order item's product one query at a time (`Puddle/payment/views.py:34`)
- F-01 [P2] fixed - carried forward untouched; `Puddle/item/views.py` is outside this delta and was not re-examined, so it stays `fixed`

### Remaining risk

- No test runner or test command exists in this project (`AGENTS.md` Commands; every app's `tests.py` is an empty stub), so the tests lens had no coverage signal to evaluate and no regression net exists for checkout. Build-plan item 15 already names "order creation from a cart" and the Stripe webhook transitions as the first targets; this change is exactly that logic.
- No `Verify`, lint, typecheck, or build command is configured, so none could corroborate the review.
- `makemigrations --check --dry-run` could not be run (no virtualenv, Django not importable), so "no further model/migration drift" is a reading of the files, not a machine-confirmed result.
- `Check required` was `no`, so the spec's own Verify steps were not executed. Nothing in this review confirms at runtime that a logged-in checkout completes end to end through Stripe test mode with `Order.user` set, nor that the two logged-out redirects fire. Those three steps remain the manual proof.
- F-03 is recorded `unverified` for that reason. The missing `paid` guard and the never-cleared session key are statically confirmed, but whether a second Stripe Checkout session actually settles was not exercised. It is pre-existing and outside the introduced delta, so it does not block this receipt, but it should be confirmed and repaired before checkout is considered finished.
- Celery (`order_created.delay`) and the Stripe webhook path were read, not run; no broker or Stripe endpoint was exercised.
