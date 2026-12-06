# Feature: Seller ratings & reviews

**From build-plan:** feature 9

**Status:** verified
**Branch:** feature/seller-ratings-reviews

## Goal

Let a buyer leave a 1-5 star rating and optional comment for a seller after a
completed (paid) order, and show that feedback on the seller's item pages and
dashboard.

## In scope

- A `Review` model linking a completed `Order`, the seller (`User`) being
  rated, and the reviewer (buyer `User`), with a rating and an optional
  comment.
- One review per seller per order (a buyer who bought from the same seller
  again in a later order can leave a new review for that order).
- An entry point on the item detail page: a signed-in buyer who has a paid
  order containing that item, and hasn't already reviewed that order's
  seller, sees a "Rate seller" link/form; after submitting, the page shows
  their rating instead of the form.
- The seller's aggregate rating (average + review count) shown next to the
  seller's name on the item detail page.
- The logged-in seller's own received reviews (rating, comment, reviewer,
  date), plus the same aggregate summary, shown on their dashboard
  (`/dashboard/`).
- Server-side enforcement of eligibility and one-review-per-order-per-seller,
  independent of what the template shows (a direct POST to the review URL for
  an ineligible or already-reviewed order must not create a second row or
  leak another buyer's ability to review).

## Out of scope

- Editing or deleting a submitted review.
- A seller response/reply to a review.
- Showing the aggregate rating on the browse-listing cards (`item/items.html`)
  or seller-facing moderation of reviews - both stay out to keep this slice
  small; either can be added later without changing the data model.
- A general "my orders" / order-history view (build-plan item 11). This
  feature does not add one; the item detail page is the only entry point to
  leaving a review for now.
- Notifying the seller that they received a review (build-plan item 12).

## Build loop

One review packet covers this whole spec (`workflow.stepReview: "feature"`):
implement every build step below in order, keep the app working after each
one, and stop for review once all steps are done. Checkpoint commits are
disabled (`workflow.checkpointCommits: "disabled"`), so don't commit between
steps; `/complete` makes the single feature commit after review passes.

## Build steps

- [x] 1. Add a new `review` Django app with the `Review` model: `order` (FK ->
      `orders.Order`, `related_name="reviews"`), `seller` (FK -> `User`,
      `related_name="reviews_received"`), `reviewer` (FK -> `User`,
      `related_name="reviews_written"`), `rating` (`PositiveSmallIntegerField`,
      validators 1-5), `comment` (`TextField`, `blank=True`), `created_at`
      (auto). `Meta.unique_together = ("order", "seller")`,
      `ordering = ("-created_at",)`. Register the app in `INSTALLED_APPS`,
      generate the migration, and register `Review` in `review/admin.py`
      (plain `admin.site.register`, matching `item`/`conversation`).
      **Done when:** `python manage.py migrate` applies the new migration with
      no errors and `Review` rows are visible and creatable in `/admin/`.

- [x] 2. Add `ReviewForm` (`rating`, `comment`, styled like
      `ConversationMessageForm`'s widget classes) and a `review_new` view at
      `/reviews/item/<item_pk>/new/` (app `review`, namespaced). The view is
      `@login_required` and, before rendering or accepting the form:
      - 404s if the requesting user is the item's seller.
      - 404s unless there is an `OrderItem` for this item whose `order.user`
        is the requesting user and `order.paid` is `True` (the completion
        signal per the data-model lock: key off `Order.paid`, not
        `Item.is_sold`).
      - 404s if a `Review` already exists for that `(order, seller)` pair
        (read-eligibility and the create path share this check, so a direct
        POST replay can't create a duplicate).
      On valid POST, save the review with `order`, `seller`, and `reviewer`
      set from the resolved order/item/request.user, then redirect to
      `item:detail`.
      **Done when:** submitting a valid rating on an eligible item creates
      exactly one `Review` row and redirects to the item detail page; a
      second submit attempt for the same order/seller (form replay or direct
      POST) returns 404 instead of a second row; a non-buyer or unpaid-order
      request also 404s.

- [x] 3. Add the `review/new.html` template (extends `core/base.html`, matches
      existing form styling) and wire the item detail page
      (`item/templates/item/detail.html`) to show, for an eligible signed-in
      buyer, a "Rate seller" link to that form, or, if they already reviewed
      that order's seller, their submitted rating instead of the link. Pass
      the eligibility flag and any existing review from `item.views.detail`.
      **Done when:** the detail page of a purchased, unreviewed item shows
      "Rate seller" to the buyer who bought it; after submitting, the same
      page shows the buyer's own rating instead of the link; a different
      user, the seller, or an anonymous visitor sees neither.

- [x] 4. Show the seller's aggregate rating (average rating to one decimal
      place + review count, or "No reviews yet") next to "Seller:" on
      `item/detail.html`, computed from `Review.objects.filter(seller=...)`.
      Cache it per seller (`cache.get`/`cache.set`, timeout matching the
      existing per-listing caches) and `cache.delete` that key when a review
      is created in step 2's view, following the invalidate-on-write pattern
      already used in `item/views.py` and `payment/webhooks.py`.
      **Done when:** an item detail page for a seller with reviews shows the
      average and count; a seller with none shows "No reviews yet"; a new
      review for that seller changes the number shown on the next page load
      without a stale cache hit.

- [x] 5. Add the same aggregate summary plus a list of the logged-in seller's
      received reviews (rating, comment, reviewer's username, date, newest
      first) to `dashboard/index.html`, sourced in `dashboard/views.py`
      alongside the existing `items` query.
      **Done when:** `/dashboard/` for a seller with reviews lists them
      newest-first with rating and comment; a seller with none sees an
      empty-state message instead of an empty list.

## Files / areas

- `Puddle/review/` (new app): `models.py`, `forms.py`, `views.py`, `urls.py`
  (`app_name = "review"`), `admin.py`, `apps.py`, `migrations/`,
  `templates/review/new.html`
- `Puddle/django_project/settings/base.py` - add `"review.apps.ReviewConfig"`
  to `INSTALLED_APPS`
- `Puddle/django_project/urls.py` - `path("reviews/", include("review.urls",
  namespace="review"))`
- `Puddle/item/views.py`, `Puddle/item/templates/item/detail.html` - seller
  aggregate + rate/rated state
- `Puddle/dashboard/views.py`, `Puddle/dashboard/templates/dashboard/index.html`
  - received-reviews list + aggregate

## Data / contracts

- `Review(order FK orders.Order related_name="reviews", seller FK User
  related_name="reviews_received", reviewer FK User
  related_name="reviews_written", rating PositiveSmallIntegerField
  [MinValueValidator(1), MaxValueValidator(5)], comment TextField blank=True,
  created_at DateTimeField auto_now_add)`. `unique_together = ("order",
  "seller")` is the sole dedupe rule (an order has exactly one buyer, so
  `(order, seller)` already implies the reviewer).
- Eligibility for review creation, checked server-side every time (not just
  to decide what the template shows): `request.user` is authenticated, is not
  `item.created_by`, and owns a paid `OrderItem` for that specific `item`
  (`OrderItem.objects.filter(product=item, order__user=request.user,
  order__paid=True)`); no existing `Review` for that resolved `(order,
  seller)` pair. Any failed check is a 404, matching the existing
  `get_object_or_404` / 404-on-ineligible style used elsewhere in the
  codebase (no `django.contrib.messages` flash pattern exists here to reuse).
- New route: `POST/GET /reviews/item/<item_pk>/new/` -> `review:new`.
- Seller aggregate: `Review.objects.filter(seller=seller_id).aggregate(Avg
  ("rating"), Count("id"))`, cached under a seller-id-keyed key and
  invalidated with `cache.delete` on the write path (no version-counter
  needed here, unlike the browse-listing cache, since there's exactly one key
  per seller).

## Testing

No test runner is configured yet (`AGENTS.md` Commands has none;
`coding-standards.md` confirms every `tests.py` is still an empty stub), so
this spec adds no automated tests and the test gate stays off. Verify
manually against the dev server:

1. As user A, list an item; as user B, buy it and reach a paid order (either
   a real Stripe test-mode checkout, or flip `Order.paid = True` for a
   cart-created order via `/admin/` to simulate the webhook for a fast local
   check).
2. As user B, open the item's detail page: confirm "Rate seller" appears,
   submit a rating + comment, confirm the page now shows the submitted
   rating instead of the link, and that re-visiting or re-posting to the same
   URL no longer creates a second row (check `/admin/` or the dashboard
   count).
3. As user A (the seller), open `/dashboard/`: confirm the new review and
   updated aggregate appear.
4. As an anonymous visitor and as an unrelated user C, open the same item
   detail page: confirm neither sees a "Rate seller" prompt, only the
   aggregate.

Run `/tests` later if real coverage for this logic (eligibility, dedupe,
aggregate) becomes worth automating.

## Notes for the AI

- Match existing conventions: function-based views, `@login_required` on any
  view touching a specific user's data, `ModelForm` with Tailwind widget
  classes (see `conversation/forms.py`), plain `admin.site.register(...)`
  (see `item/admin.py`, `conversation/admin.py`), and `Puddle/<app>/tests.py`
  left as the standard empty stub since no test runner exists yet.
- Key completion off `Order.paid`, never off `Item.is_sold` - the data model
  lock in the overview reserves `is_sold` for browse/purchase availability,
  and `Order.paid` is already the field the Stripe webhook sets exclusively.
- An `Order` can hold items from multiple different sellers (the cart is one
  global session cart, not scoped to a single seller), which is why `Review`
  keys off `(order, seller)` rather than `order` alone - a buyer who bought
  from two sellers in one order can and should leave two separate reviews.
- `review/models.py` importing `orders.models.Order` and `item.models.Item`
  directly is safe here (no import back from `orders` or `item` into
  `review`); `item/views.py` importing `review.models.Review` is likewise a
  one-directional dependency, so no string `"app.Model"` FK indirection is
  needed the way `OrderItem.product` uses it for `item`.
- No `django.contrib.messages` usage exists anywhere in the codebase today;
  don't introduce it just for this feature's ineligible/duplicate cases -
  follow the existing 404-or-silent-redirect style instead.
- Keep new view functions under ~50 lines; split the eligibility check into a
  small helper if `review_new` grows past that reusing it from step 3's
  template-context computation in `item.views.detail`.

## Independent review

**Status:** passed
**Target commit:** 62cc51f0154a23664fb47a72011db841ac5f3f5a
**Base commit:** fd231c76125e1b73a83ad84aad8935b1181d8e4e
**Base ref:** main
**Spec hash:** 111ad8f79f93bfeef1eaf8730cb6c2fa5ca9927d909a6f7d7247d54f0d1098d0
**Prepared by:** claude
**Builder model:** claude-sonnet-5
**Requested reviewer:** claude
**Requested model:** claude-opus-5
**Requested execution:** automatic
**Requested at:** 2026-09-08T12:22:50Z
**Workflow:** regular
**Check required:** no

**Reviewer adapter:** claude
**Reviewer model:** claude-opus-5
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Reviewed at:** 2026-09-08T12:27:45Z
**Scope:** current
**Lenses:** quality, security, performance, tests
**Verdict:** passed
**Check result:** not-required

### Commands

- `git rev-parse HEAD`: pass (equals Target commit)
- `git merge-base main HEAD`: pass (equals Base commit)
- `shasum -a 256 blueprint/context/current-feature.md`: pass (equals Spec hash)
- `git status --porcelain --untracked-files=all`: pass (only
  `blueprint/context/review.md` differs from the target)
- `git diff fd231c7..62cc51f -- Puddle/` and `git log` for the range: pass (full
  delta reviewed)
- `python3 -m py_compile` on the changed Python files (`Puddle/review/*.py`,
  `Puddle/review/migrations/0001_initial.py`, `Puddle/item/views.py`,
  `Puddle/dashboard/views.py`, `Puddle/django_project/settings/base.py`,
  `Puddle/django_project/urls.py`): pass
- Targeted `rg` searches for the new symbols, cache keys, context processors,
  `LOGIN_URL`/`CACHES`, and em dash / ellipsis characters in added lines: pass
- `python manage.py check` / `makemigrations --check` / `migrate`: unavailable
  (no virtualenv in the repo and Django is not importable from the ambient
  Python 3.13)
- Project `Verify`, lint, test, security scan, performance profile: unavailable
  (none declared in `AGENTS.md`)

### Evidence

- Freshness: `HEAD`, merge base against local `main`, and the exact spec hash
  all match the pending request; the working tree is clean apart from this file.
- Delta is one commit (`62cc51f feat: seller ratings & reviews`) over 18 source
  files plus the spec: a new `review` app (model, migration, form, service,
  view, urls, admin, template) and edits to `item/views.py`,
  `item/templates/item/detail.html`, `dashboard/views.py`,
  `dashboard/templates/dashboard/index.html`, `settings/base.py`,
  `django_project/urls.py`.
- Security: `review.views.new` enforces every rule the spec requires server-side
  and independently of the template - `@login_required`, 404 when the requester
  is `item.created_by`, 404 unless a paid `OrderItem` for that exact item is
  owned by `request.user`, and 404 when a `Review` already exists for the
  resolved `(order, seller)` pair. A direct GET or POST replay hits the same
  three gates, so no ineligible or duplicate submission reaches `save()`. The
  DB-level `unique_together = ("order", "seller")` is present in
  `review/migrations/0001_initial.py` as a second line of defence.
- Ownership: `existing_review` on the detail page is resolved from the
  requesting user's own order (`OrderItem.order` filtered by
  `order__user=request.user`), so it cannot surface another buyer's review; the
  dashboard list is scoped to `seller=request.user` behind `@login_required`.
  Anonymous requests short-circuit on `request.user.is_authenticated`, and the
  template block sits in the non-owner branch, so anonymous visitors, the
  seller, and unrelated users see only the aggregate.
- Validation: `rating` is `PositiveSmallIntegerField` with
  `MinValueValidator(1)`/`MaxValueValidator(5)`; because `rating` is a form
  field, `ModelForm._post_clean` runs those validators through
  `instance.full_clean`, so an out-of-range value posted directly is rejected
  regardless of the `Select` widget's choices. All output is
  auto-escaped; CSRF token present; no raw SQL, no `@csrf_exempt`, no secrets in
  the delta.
- Performance: the seller aggregate is a single `Avg`/`Count` aggregate cached
  per seller for 300s (matching the existing per-listing caches) and shared by
  both consumers via `review/services.py`, with `cache.delete` on the write path
  - the invalidate-on-write pattern the spec asked for, and a correct one
  (unlike the pre-existing key mismatch recorded as F-01). The dashboard list
  uses `select_related("reviewer")`, so no N+1 there. The detail page adds at
  most two uncached queries for an authenticated non-owner.
- Conventions: function-based views, `admin.site.register(Review)`,
  `app_name = "review"` with namespaced `{% url %}`, Tailwind widget classes
  mirroring `ConversationMessageForm`, `review/new.html` structurally matching
  `conversation/new.html`, `User` imported directly as in `item`/`conversation`
  models, no unused imports, no commented-out code, no `django.contrib.messages`
  introduced, no em dashes or ellipsis characters in added lines, `tests.py`
  left as the standard stub. Migration matches the model exactly (fields,
  validators, related names, ordering, `unique_together`) and depends on the
  existing `orders.0003_order_user`. No circular imports: `review` -> `item`,
  `orders`; `item.views`/`dashboard.views` -> `review`, one-directional.
- All five spec build steps are implemented and their "Done when" conditions are
  satisfied by the code as written, with the one narrow exception recorded as
  F-08.

### Findings

- F-06 [P2] open - review eligibility rule duplicated between
  `review/views.py` and `item/views.py` with no shared implementation
- F-07 [P3] open - concurrent duplicate submit surfaces an `IntegrityError`
  500 instead of the intended 404 (no duplicate row is created)
- F-08 [P3] open - `_paid_order_for` resolves the oldest matching paid order
  and its docstring asserts a single-purchase invariant the code does not hold
- F-09 [P3] open - dashboard loads a seller's entire review history unbounded
  and uncached
- No P0 or P1 finding was raised by this pass; no existing finding (F-01 to
  F-05) was re-examined or changed, since none of their files or lines fall in
  this delta.

### Remaining risk

- No `Verify`, lint, test, security-scan, or performance command is declared in
  `AGENTS.md`, so none could be run. This review is static: `python3 -m
  py_compile` proves the changed files parse, nothing more.
- `python manage.py check`, `makemigrations --check`, and `migrate` were
  unavailable (no virtualenv in the repo; Django is not importable from the
  ambient Python 3.13). The migration was verified by reading it against the
  model, not by applying it, so step 1's "migrate applies with no errors" and
  the `/admin/` visibility claim are unconfirmed here.
- Check was not required for this request, so no browser or runtime evidence was
  gathered. Every "Done when" in the spec is confirmed by code reading only; the
  spec's four-step manual verification (paid order, submit, seller dashboard,
  anonymous/unrelated views) has not been exercised in this session.
- The eligibility, dedupe, and aggregate logic is exactly what
  `coding-standards.md` and build-plan item 15 name as worth automating, and it
  currently has zero automated coverage. F-06 raises the cost of that gap: two
  unsynchronized copies of one rule with no test to catch a divergence.
- F-07's race window and F-08's repeat-purchase path are both reasoned from the
  code, not reproduced; neither could be exercised without a running stack.
- Adapter, model, and fresh-subagent context are declared metadata. This
  reviewer ran as `claude` / `claude-opus-5` with no builder transcript, matching
  the request, but Blueprint cannot prove that cryptographically.
