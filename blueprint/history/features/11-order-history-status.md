# Feature: Order history & status

**From build-plan:** feature 11

**Status:** verified (all steps and checks passed, awaiting `/complete`)

## Goal

Buyers can see their own past orders with each order's real payment status, and
sellers can see which of their items have been sold through an order and whether
that order was paid, so order state is visible without touching the database or
Stripe directly.

## In scope

- A buyer-facing "My Orders" page at `/orders/history/` listing the logged-in
  user's orders, newest first, each with its items, total, created date, and
  payment status ("Paid" / "Pending")
- A seller-facing "Sold items" page at `/dashboard/sold/` listing orders that
  contain this seller's items, each with the seller's item lines, order date,
  and the same payment status
- A "My Orders" nav link for authenticated users, and a "Sold items" link on
  the seller dashboard page
- Empty states for both pages

## Out of scope

- Pagination, filtering, or a per-order detail page
- Any buyer-identifying data (name, email, address) shown to the seller
- Stripe payment links (`Order.get_stripe_url`) on user-facing pages
- A "canceled" order state: none exists in the data model, and
  `payment_canceled` intentionally touches nothing
- Re-deriving sold state from `Item.is_sold` (see the overview's data-model
  lock: key off `Order` completion)
- Any change to checkout, the webhook, or cached views

## Build loop

Per `blueprint/config.json`: `workflow.stepReview` is `feature`, so present
one review packet after all steps rather than after each step.
`workflow.checkpointCommits` is disabled, so no per-step commit prompts.
`/complete` creates the final feature commit.

Work on branch `feature/order-history-status`.

## Build steps

1. [x] Add the buyer "My Orders" page.
   - `orders/views.py`: function-based `@login_required` `history(request)`
     rendering `request.user.orders` (the model's Meta ordering is already
     `-created`) with each order's items via a single `Prefetch` of
     `OrderItem` + `select_related("product")`.
   - `orders/urls.py`: `path("history/", views.history, name="history")`,
     reachable at `/orders/history/` through the existing `/orders/` include.
   - Template `orders/order/history.html` extending `core/base.html`,
     matching the app's existing `orders/order/` layout. Per order: created
     date, item rows (name, quantity, price snapshot from `OrderItem.price`),
     `order.get_total_cost()` total, and the status label. Empty state ("You
     haven't placed any orders yet") with a Browse link to `item:items`.
     Text-only rows: no images rendered.
   - `core/templates/core/base.html`: add a "My Orders" link in the
     authenticated nav section, next to Favorites.
   - Done when, verified against the running Django runtime: a logged-in
     user's `/orders/history/` shows only their own orders with correct
     "Paid"/"Pending" labels; another user's orders are absent; an order with
     no items still renders; the empty state shows when none exist; an
     anonymous request redirects to `/login/`; `manage.py check` is clean.

2. [x] Add the seller "Sold items" page.
   - `dashboard/views.py`: function-based `@login_required` `sold_items(request)`
     reading `Order.objects.filter(items__product__created_by=request.user)
     .distinct()` with a `Prefetch("items", queryset=OrderItem.objects.filter(
     product__created_by=request.user).select_related("product"))` so each
     order shows only this seller's lines in one query. No caching (order
     status changes via the webhook; the dashboard index's cached-items
     pattern is not reused for status reads).
   - `dashboard/urls.py`: `path("sold/", views.sold_items, name="sold_items")`,
     reachable at `/dashboard/sold/`.
   - Template `dashboard/sold_items.html` extending `core/base.html`. Per
     order: created date, this seller's item rows (name, quantity, price
     snapshot), and the status label. Empty state ("You haven't sold anything
     yet"). Text-only rows: no images rendered.
   - `dashboard/templates/dashboard/index.html`: add a "Sold items" link on
     the dashboard page (near the My items heading).
   - Done when: a logged-in seller's `/dashboard/sold/` shows only orders
     containing their items with only their lines and correct status labels;
     a buyer of their items does not see the page's data attributed wrongly
     (only the seller sees their lines); the empty state shows for a seller
     with no sales; anonymous requests redirect to `/login/`; the dashboard
     link renders; `manage.py check` is clean.

## Files / areas

- `Puddle/orders/views.py` - new `history` view
- `Puddle/orders/urls.py` - `orders:history` route
- `Puddle/orders/templates/orders/order/history.html` - buyer page
- `Puddle/dashboard/views.py` - new `sold_items` view (cross-app read of
  `orders.models`, following the existing pattern of importing review/item
  models here)
- `Puddle/dashboard/urls.py` - `dashboard:sold_items` route
- `Puddle/dashboard/templates/dashboard/sold_items.html` - seller page
- `Puddle/dashboard/templates/dashboard/index.html` - "Sold items" link
- `Puddle/core/templates/core/base.html` - "My Orders" nav link

## Data / contracts

- Status vocabulary: "Paid" when `order.paid` is true, otherwise "Pending".
  Per the overview lock, the Stripe webhook is the only writer of
  `Order.paid` outside manual admin action; `payment_canceled` leaves the
  order Pending (still awaiting payment). No third state is introduced.
- Buyer page reads only `request.user.orders` (FK `Order.user`,
  `related_name="orders"`). The column is nullable (`SET_NULL`), so
  pre-fix/anonymous orders with a null user appear in no one's history; that
  is intended tenant behavior.
- Seller page filters by product ownership
  (`items__product__created_by=request.user`), never by any request body; a
  seller sees only their own lines within each order.
- Money rendering uses the `OrderItem.price` decimal snapshot for line prices
  and `order.get_total_cost()` for the total; `Item.price` (float) and any
  fee/percentage are not shown (fees are deferred to build-plan item 13).
- Routes (namespaced, never hardcoded in templates):
  - `orders:history` - `/orders/history/`
  - `dashboard:sold_items` - `/dashboard/sold/`
- `OrderItem.product` has `on_delete=CASCADE`, so deleting an item removes its
  order items and changes historical totals; that pre-existing behavior is
  left untouched.

## Testing

No test command exists in AGENTS.md (every `tests.py` is an empty stub), so
this feature has no automated-test requirement and makes no test claims.
Verify with the Django test client against the real database (probes wrapped
in a rolled-back transaction, as in the favorites feature), covering both
pages' status labels, tenant scoping, and empty states, plus `manage.py
check`. No browser-test harness exists; UI claims beyond that remain for the
user to observe.

## Notes for the AI

- Follow the favorites feature as the structural template: function-based
  views, `@login_required`, namespaced URLs, templates extending
  `core/base.html`, teal accent, white cards on gray.
- Key off `Order`/`OrderItem` for status, never `Item.is_sold`; the overview
  lock says new features should key off Order completion.
- Do not cache either view: order status changes asynchronously via the
  webhook, and a cached status could stay stale for the cache timeout. The
  dashboard index's own-items cache is unrelated and stays as is.
- The seller view lives in the dashboard app (the seller-facing home) and
  reads `orders.models` cross-app, mirroring how it already imports review
  and item models.
- Text-only rows are deliberate: `{{ item.image.url }}` is unguarded in the
  existing item/dashboard templates and 500s for imageless items (a known
  pre-existing bug, out of scope); these new pages simply do not render
  images.
- Buyer identity shown to sellers (or not) is not part of the feature line;
  if that is wanted later it is a separate decision, not scope added here.

## Independent review

**Status:** passed
**Target commit:** 595b09ae8a34ccb9b16d14894e4b7919e4ed314a
**Base commit:** 733cf2e15e13df61def34e6c37ae81a0106b8e78
**Base ref:** main
**Spec hash:** a1512207e2bebf4e52b766bc2c2da6ab34116967d32636178b6d8730a4d40a7c
**Builder adapter:** claude
**Builder model:** claude-opus-5-5
**Requested reviewer:** claude
**Requested model:** claude-opus-5-5
**Requested execution:** automatic
**Reviewer adapter:** claude
**Reviewer model:** claude-opus-5-5
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Check result:** not-required
**Reviewed at:** 2026-10-23T17:50:45Z
**Lenses:** quality, security, performance, tests

### Commands

- `git rev-parse HEAD`, `git merge-base main HEAD`, spec `shasum -a 256`, `git status --porcelain`: pass
- `DJANGO_SETTINGS_MODULE=django_project.settings.local python manage.py check` (scratch virtualenv): pass, no issues
- Scratch Django test-client probe, in-memory SQLite test database, locmem cache: pass, 24/24 assertions
- Test command, lint/typecheck, browser tests: unavailable (none declared)

### Evidence

- Both views are `@login_required`; anonymous requests redirect to `/login/`
- Buyer sees only `request.user.orders`; seller sees only orders containing their items, once each, with only their own lines
- Seller page renders no buyer name, email, address, or order total; item names are autoescaped
- Paid/Pending derives only from `Order.paid`; neither page is cached
- Line prices from the `OrderItem.price` snapshot, total from `get_total_cost()`; itemless orders render
- 3 queries per page, constant as orders grow
- Empty states and the dashboard "Sold items" link render

### Findings

- F-15 [P3] open - Order card and Paid/Pending status vocabulary are copied verbatim into two templates (remains in the live ledger)
- No P0 or P1 finding raised

### Remaining risk

- No committed automated tests protect the tenant-scoping filters
- No lint, typecheck, or browser harness; narrow-screen nav layout not observed
- Both pages are unbounded (pagination out of scope); seller page includes abandoned pending orders
- `OrderItem.product` cascade on item delete (pre-existing) changes buyer history totals
- Dashboard index 500s for sellers with an imageless item (pre-existing, out of scope)
