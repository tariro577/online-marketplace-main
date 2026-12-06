# Findings

> **Generated file.** The findings ledger: review findings raised by `/audit`
> against the work in progress, each with a durable ID, severity (P0-P3), and
> status. `/implement` marks repaired findings `fixed`, a later `/audit` pass
> moves them to `closed`, and `/complete` refuses to merge while any P0 or P1
> finding is `open` or `fixed`, then archives resolved findings with the work
> and resets this file.

### F-01 [P2] open - Item write paths never actually invalidate the browse-listing cache

**File:** Puddle/item/views.py:17 (cache key set/read), :86, :108, :124-127 (cache key deleted)
**Found:** 2026-09-08 by /audit (scope: current; lens: quality, performance)
**Why it matters:** `items()` caches the `/items/` browse results under
`f"all_items_{query}_{category_id}_{request.user.id}"` (line 17), but `new()`,
`delete()`, and `edit()` all call
`cache.delete(f"user_{request.user.id}_all_items")` - a completely different
string - to try to invalidate it. The two key formats never match, so
`cache.delete()` is a silent no-op on every create, edit, and delete: the
public browse page can show a just-created item as missing, a just-deleted
item as still listed, or a freshly-sold/edited item stale, for up to the
300-second cache timeout. This is directly inside the `items()` view function
the reviewed fix modified (though the mismatch itself predates commit
`403c4e7` and was not introduced by it).
**Suggested fix:** Make the invalidation key exactly mirror the read key (it
needs the same `query`/`category_id`/`user.id` axes, which the write paths
don't have available), or replace the per-combination cache key with a
version/tag-based invalidation (e.g. bump a `items_cache_version` counter on
any write and fold it into the read key) so a single write invalidates every
cached variant.
**Resolution:** Fixed on `fix/browse-listing-cache-invalidation` - replaced the
mismatched `cache.delete(f"user_{request.user.id}_all_items")` calls in
`new()`, `delete()`, and `edit()` with a version-tag bump
(`_bump_items_cache_version()`), and folded that version into the `items()`
read key. A single write now invalidates every cached query/category/user
variant.
Reopened 2026-10-23 by /audit independent (seller payouts, target `cd06866`).
The `item/views.py` repair is present and correct: `new`, `edit`, and `delete`
bump the version that `items()` folds into its read key. But the defect also
covered "a freshly-sold ... item stale", and the sold write path was never
repaired. `payment/webhooks.py:71-72` still deletes
`f"all_items_{item.category_id}_{item.created_by.id}"`, a key that has no
version, query, or viewer segment and so matches no `items()` key. Sold items
stay in the cached browse listing for up to the 300-second timeout. Remaining
fix: call `_bump_items_cache_version()` (or a shared helper) from the webhook
in place of that `cache.delete`.

### F-02 [P2] open - Checkout payment view still resolves the Order without scoping it to `request.user`

**File:** Puddle/payment/views.py:18
**Found:** 2026-09-08 by /audit (scope: current; lens: security)
**Why it matters:** The fix adds `Order.user` and `@login_required` to
`payment_process`, but the lookup is still
`get_object_or_404(Order, id=order_id)` with `order_id` taken only from
`request.session["order_id"]`. The new ownership column exists and is not used
as an authorization predicate anywhere. Today there is no confirmed cross-user
path (Django's `login()` flushes a session that already held a different user's
`SESSION_KEY`, and `logout()` flushes outright), so this is defence in depth
rather than a live break. It matters because the session key is now the only
thing standing between a logged-in request and an arbitrary `Order` row: any
future code that seeds `session["order_id"]` from a parameter, any session
carry-over path, or a pre-fix anonymous order whose session survived a later
login all become authorization failures instead of 404s. It also leaves the
stated purpose of the fix (authorize "you were the buyer") only half wired up.
**Suggested fix:** Scope the lookup to the owner:
`order = get_object_or_404(Order, id=order_id, user=request.user)`. One line, no
behaviour change for the legitimate flow, and it turns the new column into a
real guard.
**Resolution:**

### F-03 [P1] unverified - `/payment/process/` can be replayed for an already-paid order

**File:** Puddle/payment/views.py:16-52 (no `paid` guard), Puddle/orders/views.py:35 (session key set), Puddle/payment/templates/payment/process.html:40-46 (unconditional Pay Now form)
**Found:** 2026-09-08 by /audit (scope: current; lens: security)
**Why it matters:** Three facts are confirmed by reading the code. (1)
`payment_process` never checks `order.paid` before building a Stripe Checkout
session. (2) Nothing ever removes `request.session["order_id"]`:
`orders/views.py:35` is the only writer, `payment/views.py:17` the only reader,
and neither `payment_completed`, `payment_canceled`, nor
`payment/webhooks.py` clears it. (3) `payment/process.html` renders an
unconditional "Pay Now" form that POSTs back to `payment:process`. So a
logged-in buyer who has already paid, and whose session still carries the same
`order_id`, can reach `/payment/process/` again (browser Back from the Stripe
page, or typing the URL) and mint a second Checkout session for the same order,
producing a duplicate charge against one order record. This is pre-existing
behaviour, not introduced by this change, but it sits in a function this fix
modified and it is now more consequential: the duplicate charges land on an
order attributed to a named `User`.
**Unverified because:** the Stripe-side outcome cannot be exercised from this
review. There is no test runner and no `Verify` command in the project, and
`Check required` was `no` for this request, so no Stripe test-mode run
confirmed that the second session actually settles. The missing guard itself is
confirmed statically.
**Suggested fix:** Guard the entry point (`if order.paid: return
redirect("payment:completed")`) and drop `request.session["order_id"]` once the
order reaches a terminal state, so a stale key cannot resurrect a finished
checkout. Confirm with a Stripe test-mode pass through the flow.
**Resolution:**

### F-04 [P2] open - Empty cart produces an owned but itemless Order, then a 500 at Stripe

**File:** Puddle/orders/views.py:15-38
**Found:** 2026-09-08 by /audit (scope: current; lens: quality)
**Why it matters:** `order_create` never checks that the cart is non-empty.
`OrderCreateForm` only validates the billing fields, so a POST to
`/orders/create/` with an empty cart saves an `Order`, creates zero
`OrderItem`s, clears the (already empty) cart, queues the confirmation email,
and redirects to `payment:process`. Paying there sends `line_items: []` to
`stripe.checkout.Session.create` (`payment/views.py:30,49`), which Stripe
rejects and nothing catches, so the buyer gets a 500. Pre-existing, but it
lands squarely in the function this fix changed, and the junk row is now
attributed to a real `User`, which is exactly the signal `Order.user` was added
to make trustworthy for build-plan items 9 and 11.
**Suggested fix:** Return early when `len(cart) == 0` (redirect to
`cart:cart_detail` or the item list) before saving the order, keeping the check
in the view alongside the existing cart read rather than in the billing form.
**Resolution:**

### F-05 [P3] open - Payment summary loads each order item's product one query at a time

**File:** Puddle/payment/views.py:34, Puddle/payment/templates/payment/process.html:22-31
**Found:** 2026-09-08 by /audit (scope: current; lens: performance)
**Why it matters:** `for item in order.items.all()` at `payment/views.py:34`
touches `item.product.name` without `select_related`, and `process.html` walks
the same relation again for `item.product.name` and `item.product.image`. Each
row costs an extra query, so the checkout summary is N+1 in the number of cart
lines. N is bounded by the cart size so the impact is small today, but this is
the checkout hot path and the fix is one call. Pre-existing, in a function this
change touched. (`OrderAdmin.list_display` gaining `"user"` does not have the
same problem: Django's changelist auto-applies `select_related()` when
`list_display` contains a related field and `list_select_related` is left at
its default.)
**Suggested fix:** Iterate `order.items.select_related("product")` in the view
and pass that queryset to the template instead of relying on `locals()`.
**Resolution:** Still open. 2026-10-23 independent review of 17c re-examined the
rebuilt `process.html` (now lines 21-30): it still walks `order.items.all` and
reads `item.product.name`, `.image_url`, and `.image` per row, and the GET path
still renders from `locals()` without `select_related`. The template change
added no new per-row relation, so the defect is unchanged, not worse.

### F-06 [P2] open - Review eligibility rule is written twice, in two apps, with no shared source

**File:** Puddle/review/views.py:13-24 (`_paid_order_for` + the duplicate check at :39-43), Puddle/item/views.py:103-117
**Found:** 2026-09-08 by /audit (scope: current; lens: quality)
**Why it matters:** The same two-part rule - "a paid `OrderItem` for this exact
item belonging to `request.user`" and "no existing `Review` for that
`(order, seller)` pair" - is implemented independently in both places, as
byte-identical ORM expressions
(`OrderItem.objects.filter(product=item, order__user=..., order__paid=True)
.select_related("order").first()`, then a `Review.objects.filter(order=...,
seller=...)` lookup). `review.views.new` is the authorization gate;
`item.views.detail` is the UI that decides whether "Rate seller" renders. They
must agree, and nothing makes them agree: the two copies are only correct today
because they were typed the same way. Any later change to eligibility (a
refund/cancelled state, an `Order.paid` replacement, a different dedupe key)
that lands in one copy silently desynchronizes the pair, producing either a
"Rate seller" link that 404s on click or a hidden link for a buyer who is in
fact eligible. `coding-standards.md` ("Business rules that don't belong in a
view or template ... not duplicated across views") and the spec's own note
("split the eligibility check into a small helper ... reusing it from step 3's
template-context computation in `item.views.detail`") both call for one
implementation. The feature already introduced `review/services.py` as the
shared home for exactly this kind of cross-app read, so the seam exists and is
simply unused.
**Suggested fix:** Move `_paid_order_for` (and the "already reviewed" lookup)
into `review/services.py` next to `seller_rating_summary`, e.g. a single
`review_state_for(item, user) -> (can_review, existing_review)`, and call it
from both `review.views.new` and `item.views.detail`. No behavior change; it
removes the second copy of the rule.
**Resolution:**

### F-07 [P3] open - Concurrent duplicate review submit returns a 500 instead of the intended 404

**File:** Puddle/review/views.py:39-49, Puddle/review/forms.py:6-9
**Found:** 2026-09-08 by /audit (scope: current; lens: quality, tests)
**Why it matters:** Duplicate prevention rests on the `Review.objects.filter(
order=order, seller=seller).exists()` pre-check at `views.py:39`, which is not
atomic with the `review.save()` at :49. The form cannot back it up: `ReviewForm`
declares only `("rating", "comment")`, so `order` and `seller` are in
`ModelForm._get_validation_exclusions()`, and Django skips any `unique_together`
check that involves an excluded field - the `("order", "seller")` constraint is
never validated in `full_clean`. Two POSTs in flight at once (a double-clicked
"Submit review", a retried request) therefore both pass `exists()`, and the
loser raises an unhandled `IntegrityError` from the DB constraint, which Django
renders as HTTP 500. The database constraint does hold, so no duplicate row is
created and the spec's data guarantee is intact; the defect is the error
surface, in a codebase whose stated convention for every other ineligible case
here is a clean 404. The window is small (both requests must reach `save()`
before either commits) and there is no test runner to exercise it, hence P3.
**Suggested fix:** Wrap the save in `try: ... except IntegrityError: raise
Http404`, so the race lands on the same response as the sequential replay path.
**Resolution:**

### F-08 [P3] open - `_paid_order_for` returns the oldest paid order and documents an invariant the code does not hold

**File:** Puddle/review/views.py:13-24, Puddle/item/views.py:106-112
**Found:** 2026-09-08 by /audit (scope: current; lens: quality)
**Why it matters:** The docstring claims "An item can only be bought once (it
drops out of browsing once sold), so at most one paid order can ever match
here." That is not enforced anywhere: `cart.views.cart_add` (`cart/views.py:11`)
does not check `is_sold`, and `item.views.detail` still renders the Add to Cart
form for a sold item, so the same buyer can purchase the same item again after
it is marked sold. When two paid orders do match, `.first()` on an unordered
queryset resolves to the lowest `pk`, i.e. always the oldest order. Once that
order's `(order, seller)` review exists, `can_review` is permanently `False`
for that item and `review:new` 404s forever, so the buyer can never review the
later order. The spec explicitly allows that second review ("a buyer who bought
from the same seller again in a later order can leave a new review for that
order"). Narrow in practice - it needs a repeat purchase of one specific item,
and the repeat-purchase-of-a-sold-item path is itself pre-existing and outside
this feature - so this is a P3 rather than a correctness blocker.
**Suggested fix:** Either drop the false claim and pick the first order with no
review for this seller (order by `order_id` explicitly and skip already-reviewed
pairs), or keep the single-order assumption and state it as a deliberate
simplification rather than as a fact about the data.
**Resolution:**

### F-09 [P3] open - Dashboard loads every review a seller has ever received, unbounded and uncached

**File:** Puddle/dashboard/views.py:28, Puddle/dashboard/templates/dashboard/index.html:76-91
**Found:** 2026-09-08 by /audit (scope: current; lens: performance)
**Why it matters:** `Review.objects.filter(seller=request.user)
.select_related("reviewer")` has no slice and no pagination, and the template
renders one card per row, so `/dashboard/` grows linearly with a seller's
lifetime review count and has no ceiling. The `select_related("reviewer")`
correctly avoids the per-row N+1, and the row is small, so this is slow-burn
rather than an immediate problem. It is worth noting because the adjacent query
in the same view caches its result for an hour (`views.py:14-22`) while this one
runs uncached on every dashboard load, and because a review list is the kind of
append-only collection that only ever gets longer.
**Suggested fix:** Slice to a recent window (e.g. `[:20]`) for the dashboard
panel, or add pagination, keeping the full history for a later dedicated view.
**Resolution:** Still open. 2026-10-23 independent review of 17c re-examined the
rebuilt `index.html`: the review list (now lines 76-91) still renders every row
of the unsliced queryset at `views.py:28`. Line references updated; 17c was
told not to change the view, so the defect is unchanged.

### F-12 [P3] open - Production database password silently defaults to `"postgres"` if the env var is unset

**File:** Puddle/django_project/settings/prod.py:22, docker-compose.yml:8-11,25-27,63-65
**Found:** 2026-09-08 by /audit (scope: full; lens: security)
**Why it matters:** `prod.py` reads `config("POSTGRES_PASSWORD",
default="postgres")` - a real deployment that forgets to set
`POSTGRES_PASSWORD` gets a trivially guessable database password with no
error or warning, rather than a startup failure. `docker-compose.yml` also
hardcodes `POSTGRES_PASSWORD=postgres` and RabbitMQ's
`RABBITMQ_DEFAULT_USER`/`PASS=guest` directly in the tracked file. This is
lower urgency than F-10/F-11 because nothing is deployed yet
(`project-overview.md`'s own `> TODO` already tracks moving `SECRET_KEY` and
"other hardcoded settings" to env vars under build-plan item 16), but the
silent `default="postgres")` fallback specifically is a distinct footgun from
a merely-hardcoded value: it will keep working, with a weak password, even
after someone believes they've externalized it via `.env` but made a typo in
the variable name.
**Suggested fix:** Drop the `default=` on `POSTGRES_PASSWORD` (and
`POSTGRES_USER`/`POSTGRES_DB` if they should also be required) so a missing
env var fails startup instead of silently degrading; fold the compose-file
credential rotation into the existing item 16 hardening pass.
**Resolution:**

### F-14 [P3] open - New source comments point at IDs in a generated ledger that `/complete` archives and renumbers

**File:** Puddle/conversation/consumers.py:42-43, Puddle/conversation/templates/conversation/detail.html:68-69
**Found:** 2026-09-08 by /audit (scope: current; lens: quality)
**Why it matters:** Both comments added by this fix cite a finding ID and a
path: "see F-10 in blueprint/context/findings.md" and the F-11 equivalent. By
the ledger's own contract, `/complete` archives resolved entries under a
work-item prefix and resets this file, so once this fix completes,
`blueprint/context/findings.md` will no longer contain F-10 or F-11, and a
later ledger starts again at `F-01` and will eventually reuse those exact IDs
for unrelated findings. The comments then point at a file that either lacks the
ID or, worse, holds a different finding under it. The intent is right and the
"why" the comments capture is genuinely worth keeping (both lines explain a
non-obvious security constraint that the code cannot state on its own, which is
what `coding-standards.md` asks for); only the pointer is unstable.
**Suggested fix:** Keep the explanatory sentence and drop the ledger citation,
or point at the durable archived reference under `blueprint/history/` once
`/complete` writes it, rather than at the live ledger path.
**Resolution:** Still open, re-examined 2026-10-26 by /audit (scope: current). 17d moved the `detail.html` F-11 comment into `Puddle/static_src/js/chat.js:31-32`, still citing "F-11 in blueprint/context/findings.md". F-11 has already been archived to `blueprint/history/fixes/chat-websocket-auth-bypass-and-stored-xss.md` and is no longer in the live ledger, so the pointer is already dangling. `consumers.py:49-50` (F-10) is unchanged.
Still open, re-examined 2026-10-26 by /audit independent (target `fa6fe6e`). `chat.js:31-32` still cites the archived F-11 by live-ledger path. No change in severity.

### F-15 [P3] open - Order card and Paid/Pending status vocabulary are copied verbatim into two templates

**File:** Puddle/orders/templates/orders/order/history.html:12-32, Puddle/dashboard/templates/dashboard/sold_items.html:13-33
**Found:** 2026-10-23 by /audit (scope: current; lens: quality)
**Why it matters:** Lines 9-28 of the buyer and seller templates are
byte-identical: the order header, the badge colour choice, the
`{% if order.paid %}Paid{% else %}Pending{% endif %}` label, and the line-item
row markup. The spec defines that status vocabulary as a data contract ("Paid"
when `order.paid`, otherwise "Pending"; "No third state is introduced"), and
`coding-standards.md` asks for business rules to live in the model rather than
be duplicated across views. Today both copies agree, but the spec itself names
the likely next change (a canceled or refunded state, fees in build-plan item
13), and any such change that lands in one template silently gives the buyer
and seller different answers about the same order. Behaviour is correct now,
so this is a consistency cleanup rather than a defect.
**Suggested fix:** Add a small `Order.status_label` property (or a
`get_status_display`-style method) next to `get_total_cost`, and move the shared
card header and line-row markup into one partial such as
`orders/order/_order_card.html` that both pages `{% include %}`, leaving the
buyer-only total line outside it.
**Resolution:** Still open. 2026-10-23 independent review of 17c re-examined
both rebuilt templates: `history.html:12-32` and `sold_items.html:13-33` are
again byte-identical (article, header, `badge-success`/`badge-neutral` Paid or
Pending choice, and line rows), as `diff` of the two ranges shows. The 17c spec
asked for "the same order-card pattern", so the copy is deliberate, but the
duplication this finding describes was carried into the new markup.

### F-16 [P2] open - A webhook delivery that fails after marking the order paid permanently drops its order notices

**File:** Puddle/payment/webhooks.py:43 (snapshot), :46-47 (paid committed), :55-77 (item loop), :81-87 (guarded notify)
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** The webhook runs in autocommit (no `ATOMIC_REQUESTS`), so
`order.paid = True` is committed at line 47 before the item loop and before
`notify_order_paid` runs at line 85. Anything that raises in between returns
a 500. One example is `cache.delete`, which uses Django's built-in
`RedisCache` in every real settings module and raises when Redis is
unreachable. Stripe then redelivers the event as designed, but the retry reads
`was_paid = True` and skips the notify call. The buyer and every seller
silently never get their `order_paid` / `item_sold` notices for that order.
This was reproduced on a scratch DB with the signature check mocked and
`cache.delete` raising on the first delivery. Delivery 1 returned 500 with
`order.paid=True` and 0 notices. Delivery 2 returned 200 and still had 0
notices. This breaks the feature goal ("notified when an order they bought or
sold from is paid") for exactly the retry path the snapshot guard was meant
to handle safely. The guard adds no idempotency the data layer lacks:
`_get_or_create_order_notice` plus the `unique_order_notification` constraint
already make repeat calls create nothing, including after a notice was read.
Payment state itself is unaffected, so this is P2, not a blocker.
**Suggested fix:** Pick one. (a) Drop the `was_paid` guard and call
`notify_order_paid(order)` on every verified paid event, relying on the
existing get-or-create plus constraint for idempotency. The only behavior
change is that a redelivery for an order paid before this feature shipped
would create its notices. (b) Keep the guard but move the guarded call to
directly after the `order.paid` save, so a later item-loop or cache failure
cannot strand it. Both need a matching spec note, since the spec currently
mandates the snapshot and the post-loop placement.
**Resolution:**

### F-17 [P3] open - Message notices add one row per read cycle, so the unbounded list grows with chat turns rather than conversations

**File:** Puddle/notification/services.py:11-24, :27-34; Puddle/notification/models.py:42-47; Puddle/notification/views.py:9-18
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** `_bump_unread_message` only matches `is_read=False`, and the
unique constraint only covers unread rows. Each time the recipient reads a
conversation (`detail` GET, "Open", or "Mark all as read") and then receives
another message, a new notification row is created and the old read row is
kept. In an ordinary back-and-forth chat, every turn adds a row. A scratch-DB
probe of 10 message-then-read cycles left 10 rows for one conversation and one
recipient. `notification_list` loads and renders every row with no slice or
pagination. The spec accepted an unbounded list "like `orders:history` and
the inbox", but those grow per order and per conversation. This list grows per
message turn, so the page cost scales with total chat activity and the page
fills with repeated "X sent you a message about Y" rows. No correctness
impact today.
**Suggested fix:** Keep one message row per (recipient, conversation). When
bumping, update the existing message notice for that pair regardless of read
state (`is_read=False`, `actor`, `updated_at`) and create only when none exists.
Then the partial unique constraint can become a plain unique constraint on
(recipient, conversation) for `kind="message"`. Alternatively, slice the list
view to a recent window.
**Resolution:**

### F-19 [P2] fixed - Retrying a failed transfer with the same idempotency key may replay Stripe's cached error for 24 hours

**File:** Puddle/payment/services.py:183-185
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** For 24 hours, Stripe returns the saved response for an
idempotency key, including error responses, once the endpoint has started
executing. Step 5's Done-when says that after a transfer fails because the
seller's `transfers` capability is disabled, "A later resend, once the account
is fixed, pays it." If Stripe saved that capability error under
`payout-order-<order>-seller-<seller>`, every resend in the next 24 hours gets
the same error back, even after the account is fixed. The payout would then
stay `failed` until the key expires. This was not run against live Stripe. The
implementation notes confirm that no test-mode run happened. Whether Stripe
saves this error, or rejects it at validation before saving, is unproven.
**Suggested fix:** Confirm it in Stripe test mode: disable transfers on a test
account, fail a payout, re-enable the account, and resend. If the error is
replayed, use the existing-transfer lookup from F-18 as the double-pay guard
and add a stored per-payout attempt counter to the key, for example
`payout-order-<o>-seller-<s>-attempt-<n>`. Increment the counter only after a
definite (4xx, non-idempotency) failure.
**Resolution:** Re-examined 2026-10-23 by /audit independent (target
`cd06866`) and still `unverified`. The key is still the fixed
`payout-order-<o>-seller-<s>` with no attempt component, and there are still
no live Stripe keys to test whether the error is replayed. The F-18 list guard
now exists, so adding an attempt counter would be safe once F-23 makes that
guard verify what it adopts.
Re-examined 2026-10-23 by /audit independent (target `ab88ad9`) and still
`unverified`. `services.py:201` still uses the fixed key with no attempt
component, and there are still no live Stripe keys. F-23 is now closed, so the
attempt-counter option in the suggested fix is safe to apply if test mode
shows the error is replayed.
Confirmed live 2026-10-23 by /implement (Stripe test mode, sandbox
`acct_1QDnmw…`). A `Transfer.create` to a never-onboarded Express account
(transfers `inactive`) with idempotency key K returned HTTP 400. A second call
with the same K returned the same 400 with response header
`idempotent-replayed: true`, so Stripe served the saved error without retrying.
This error also carried no `code`, so `_pay_one` would store the generic
`stripe_error`. The spec's exact scenario (disable a seller's `transfers`
after checkout) cannot be produced from the platform side: Stripe refuses to
unrequest `transfers` on an Express account ("at least one of card_payments,
transfers must be requested" and "card_payments without transfers is not
supported"). Impact: a definite payout failure keeps failing for 24 hours after
the cause is fixed. Stripe's 3-day webhook retries then succeed once the key
expires, and the F-23 matching guard prevents a duplicate. The result is a
delayed payout, not a lost or doubled one. Status set to `open`.
Fixed in /implement step 9 (2026-10-23). `SellerPayout.attempt` was added in migration `0002`, and the key is now `payout-order-<o>-seller-<s>-attempt-<n>`. `attempt` is incremented only after a definite `StripeError` (not `APIConnectionError` or `APIError`), so the next delivery makes a fresh request instead of receiving the cached error. Unknown outcomes, `no_connected_account`, and `transfer_mismatch` keep the same attempt. The steps 7 and 8 matching transfer-list guard prevents a double payment across attempts. Scratch probe: decline then timeout then success used keys `-attempt-0`, `-attempt-1`, `-attempt-1` and ended `paid` with attempt 1. A mismatch kept attempt 0 and created nothing.
Re-examined 2026-10-23 by /audit independent (target `2f210d7`), left `fixed`,
not closed. The original defect is gone. `services.py:201-204` builds the key
with `-attempt-<n>`, and `services.py:211-216` advances `attempt` after a
definite error, so a retry after a definite create failure is not served the
cached error. A mocked probe confirmed this: a definite create failure stored
`attempt=1`, and the next delivery paid using `-attempt-1`. The repair
introduced F-27, though. The bump also fires when the definite error came from
a lookup call (`Transfer.list` or `PaymentIntent.retrieve`) that sent no
create. Close this entry together with F-27.

### F-25 [P3] open - The transfer adoption map keeps one listed transfer per `seller_id`, so a matching transfer can be hidden behind a foreign one

**File:** Puddle/payment/services.py:155-161 (dict keyed by `metadata.seller_id`), :185-189 (mismatch check on that one entry)
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** `_OrderStripeState.existing_transfer` builds
`{metadata.seller_id: transfer}` from every transfer in `order_<id>`. When
more than one listed transfer has the same `seller_id`, later entries
overwrite earlier ones. Stripe lists newest first, so the oldest transfer
wins. `_pay_one` then checks only that one transfer. In the id-collision case
F-23 describes (two databases sharing one Stripe key), the order can hold
this deployment's own correct transfer and an older foreign one under the
same `seller_id`. The payout is then marked `failed`/`transfer_mismatch`, and
the webhook returns 500 for every redelivery, even though the seller was
paid. A scratch probe listed [own matching `tr_`, older foreign `tr_`] for
one seller, and the row ended `failed`/`transfer_mismatch` with no
`stripe_transfer_id`. This fails safe: no false `paid` and no second
transfer. The seller-facing "Payout failed" label and the admin row are
still wrong, and an admin who trusts the row could pay by hand a second
time. It needs the id collision that the spec puts out of scope, so this is
P3.
**Suggested fix:** Keep a list per `seller_id`. Adopt when any listed
transfer passes `_transfer_matches`, and record `transfer_mismatch` only
when none does. Alternatively, apply the deployment-scoped id namespace that
F-23 suggested, which removes the collision itself.
**Resolution:**

### F-27 [P3] open - Stripe lookup errors are classified as transfer outcomes, so a lookup failure advances the idempotency attempt and overwrites `unknown_outcome`

**File:** Puddle/payment/services.py:184-216 (one `try` around `existing_transfer`, `charge_id`, and `Transfer.create`), :211-216 (attempt bump)
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, security, performance, tests)
**Why it matters:** The `try` in `_pay_one` wraps the two lookups
(`Transfer.list` through `existing_transfer`, and `PaymentIntent.retrieve`
through `charge_id`) as well as `Transfer.create`. Every definite
`StripeError` raised there increments `attempt`. Step 9 bumps the attempt
because Stripe replays a saved error for the *create* key. A lookup error
sends no create, so nothing was saved under that key, and the bump only throws
the key's protection away. This matters right after an unknown outcome. Say
delivery 1 times out on `Transfer.create` with `-attempt-0`, and Stripe
created the transfer or is still creating it. If delivery 2's `Transfer.list`
then fails with, for example, a 429, the row moves to `attempt=1` and its
`error_code` changes from `unknown_outcome` to `stripe_error`. Delivery 3 then
sends `-attempt-1`. The 24-hour replay of `-attempt-0` would have returned the
original transfer, but `-attempt-1` is outside that protection. Only the
`Transfer.list` guard is left to stop a second transfer. The admin row also
stops showing that a transfer might exist. A mocked probe confirmed the
sequence: `unknown_outcome`/attempt 0, then a `RateLimitError` from
`Transfer.list` gave `stripe_error`/attempt 1 with no create sent, and the
next delivery's create used `payout-order-1-seller-2-attempt-1`. The reverse
also happens: an `APIError` from a lookup is stored as `unknown_outcome` even
though no transfer was attempted. A double payment still needs the list to miss
a transfer that Stripe created, so this is a defence-in-depth gap, not a
confirmed double pay.
**Suggested fix:** Bump `attempt` (and treat the result as a transfer outcome)
only when the exception comes from `Transfer.create`. Let lookup failures fail
the row with their own code, such as `lookup_failed`, keep the current attempt,
and keep any earlier `unknown_outcome` visible. Two small `try` blocks, one
around the lookups and one around the create, would do this.
**Resolution:**

### F-28 [P2] open - PWA manifest is served as `application/octet-stream`, so browsers may ignore it

**File:** config/nginx/default.conf.template:38-40, Puddle/static_src/brand/site.webmanifest
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality)
**Why it matters:** In the Compose/nginx stack `/static/` is served by nginx
directly with its stock `mime.types`, which has no `webmanifest` mapping.
`curl -k -I -H 'Host: alizon.com' https://127.0.0.1/static/brand/site.webmanifest`
returns `200` with `Content-Type: application/octet-stream`. The Web App
Manifest requires a JSON
MIME type (`application/manifest+json`); a manifest served as `octet-stream`
may be ignored, so the feature's stated purpose for it
(`current-feature.md` §Assets and static paths: "for home-screen and bookmark
use only") does not reliably work. The `200` status and the step 2 Done-when
("no asset 404s") hide the problem. Browser installability itself was not
exercised in this pass.
**Suggested fix:** Add a MIME mapping in the nginx config (for example
`types { application/manifest+json webmanifest; }` in the server block, or a
custom `mime.types` include) and re-check with `curl -I`; if nginx is
intentionally left stock, serve the manifest through Django with an explicit
`application/manifest+json` content type instead.
**Resolution:**

### F-29 [P2] open - The new `sh -c` web command leaves uWSGI as a child of PID 1, so it never receives SIGTERM

**File:** docker-compose.yml:21-23
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality)
**Why it matters:** `docker compose exec web ps -ef` shows PID 1 as
`sh -c "python /code/Puddle/manage.py collectstatic --noinput && uwsgi --ini ..."`
with the uWSGI master and worker as its children. Docker sends `SIGTERM` to
PID 1 only; `sh` does not forward it, so the uWSGI master never gets the stop
signal, its graceful shutdown is skipped, and in-flight requests can be dropped
when the shell exits and the container is torn down on a restart or deploy.
Before this change `wait-for-it.sh` `exec`ed uWSGI, which made it PID 1 and
gave it the signal. `docker stop` was not exercised; the process tree is the
confirming evidence.
**Suggested fix:** Exec uWSGI so it becomes PID 1:
`sh -c "python /code/Puddle/manage.py collectstatic --noinput && exec uwsgi --ini /code/config/uwsgi/uwsgi.ini"`,
or move the same two steps into a small entrypoint script that ends with
`exec uwsgi ...`.
**Resolution:**

### F-30 [P2] open - Accent buttons, input placeholders, and the warning badge miss the AA contrast contract

**File:** Puddle/assets/css/input.css:81-83 (`.btn-accent`), :137 (`placeholder:text-muted/70`), :176-178 (`.badge-warning`); used at Puddle/orders/templates/orders/order/create.html:22, Puddle/cart/templates/cart/detail.html:53, Puddle/payment/templates/payment/process.html:40
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality)
**Why it matters:** The spec's accessibility contract is "AA contrast"
(`current-feature.md` §Accessibility). Measured WCAG ratios for the new tokens:
paper `#F6F1E8` on coral `#E15B3D` (`.btn-accent`, the 14px "Place order"
button) is 3.24:1, and the coral-hover state is 4.14:1, both below 4.5:1 for
normal text; the `muted/70` placeholder composite over `paper-raised` is
2.82:1; warning `#B7791F` on the `warning/10` badge tint is 3.08:1. The
success/danger pairs pass (5.59, 5.28) and `muted` on paper passes (4.77), so
this is a specific token-combination problem rather than a global palette
failure. `.badge-warning` is defined but not yet referenced by a template; the
accent button and placeholders are live in this delta.
**Suggested fix:** Use ink text on coral (or a darker coral) so the accent
button reaches 4.5:1; use `placeholder:text-muted` (5.07:1) or a darker
placeholder; darken the warning text or lighten its tint. Re-check the pairs
with a contrast tool before closing.
**Resolution:** Still open, and wider after 17c. The 2026-10-23 independent review
of 17c re-measured paper on coral at 3.24:1 (hover 4.14:1). 17c's spec requires
`btn-accent` for the cart "Checkout" button (14px, `detail.html:53`) and the
"Pay now" button (`btn-lg`, 16px medium weight, `process.html:40`). Neither
counts as large text, so both primary money actions on 17c pages miss the
spec's own "AA contrast" goal. The badges 17c uses do pass: success 5.17:1,
danger 4.84:1, and neutral (`muted` on paper) 4.77:1. 17c uses no
`badge-warning` or `text-warning`. The token fix suggested above closes all
three call sites.

### F-31 [P3] open - Home links and manifest icon paths are hardcoded instead of using named URLs and STATIC_URL

**File:** Puddle/core/templates/components/_nav.html:4, _mobile_nav.html:4,26, _footer.html:5, Puddle/static_src/brand/site.webmanifest:11,16
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality)
**Why it matters:** `coding-standards.md` says URL names are "matched by
`{% url %}` in templates - never hardcode a path", but the three brand links
and the mobile Home tab hardcode `href="/"` even though `core:index` exists. The
manifest also hardcodes
`/static/brand/icon-*.png`; it works today because `STATIC_URL` is `static/`,
but it silently breaks if the prefix or host changes. The `request.path`
comparisons that drive `aria-current` are allowed by the spec and are not
counted here.
**Suggested fix:** Use `{% url 'core:index' %}` for the home links. For the
manifest, keep the icon paths consistent with `STATIC_URL` (a small
Django-served manifest or a documented deployment coupling), or at least note
the coupling where the manifest is maintained.
**Resolution:**

### F-32 [P3] open - New OG/Twitter titles use an em dash, against the project writing standard

**File:** Puddle/core/templates/core/base.html:24,29
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality)
**Why it matters:** `coding-standards.md` §Writing says "No em dashes (U+2014)
in generated content ... They read as AI-generated." Both new social titles
join "Passage" and "Good things, moving on." with U+2014, while the tagline
elsewhere (`_footer.html`, `index.html`) has no em dash. This is a
consistency/style drift, not a functional defect. The em-dash placeholder
returned by `ui.money` for empty values is mandated by the spec's filter
contract and is not included here.
**Suggested fix:** Replace the dash with a hyphen, comma, or colon
("Passage - Good things, moving on.") so the social titles match the tagline
and the writing standard.
**Resolution:**

### F-33 [P3] open - Browse reads a cached categories list it never renders and binds the filter form twice

**File:** Puddle/item/views.py:133-136 (cached `categories`, passed at :153), :96-97 and :147 (two bound `BrowseFilterForm`s), Puddle/item/templates/item/items.html:39
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality, performance)
**Why it matters:** The rewritten `items.html` and `_filters.html` never
reference `categories`; the category options now come from the form's
`ModelChoiceField`. The view still does a Redis read (and a re-cache on a miss)
for a value no template uses. Separately, `mobile_form` is a second bound copy
of the same form, so every browse request runs `full_clean` twice (one extra
`Category` lookup when `category` is set) and renders the category `<select>`
twice, each with its own `Category` query. The cost is small and bounded by
the category count, and behaviour is correct, so this is cleanup. It does make
the view do more work than it needs and leaves dead context that a later
reader will assume is load-bearing.
**Suggested fix:** Drop the `categories` cache block and context key (or record
in the spec that it is no longer needed), and render the mobile panel from
the same validated form, for example by passing a field-id prefix into
`_filters.html` instead of constructing a second bound form. If two forms are
kept, give the `category` field a `queryset` evaluated once per request.
**Resolution:**

### F-34 [P2] open - A suspended user's open chat socket keeps receiving the other member's messages

**File:** Puddle/conversation/consumers.py:45 (active check only in `receive`), :65 (`chat_message` delivers unchecked)
**Found:** 2026-10-23 by /audit independent (scope: current; lens: security, quality)
**Why it matters:** The spec's in-scope contract says a suspended user's "open
chat socket stop[s] working". The new `is_active` re-check runs only when the
suspended user *sends* a message. Their channel stays in the room group, so
`chat_message` keeps pushing every new message from the other member to the
suspended account until it happens to send something or the tab closes. Step
6's narrower Done-when (their next sent message is dropped and the socket
closes) is met, but the session-level promise is not: a suspended account can
keep reading a live conversation indefinitely.
**Suggested fix:** Apply the same `is_active` check in `chat_message` and close
the socket when it fails. Or, cheaper per message, have `suspend_users` send a
close event to each suspended user's channels, for example through a per-user
group joined in `connect`.
**Resolution:**

### F-35 [P3] open - Checkout's new visibility guard loads each cart item's seller one query at a time

**File:** Puddle/orders/views.py:28-31, Puddle/moderation/services.py:12-14, Puddle/cart/cart.py:54
**Found:** 2026-10-23 by /audit independent (scope: current; lens: performance)
**Why it matters:** `unavailable_items` reads `item.created_by.is_active` for
each item. `Cart.__iter__` loads items without `select_related("created_by")`,
so `order_create` POST now issues one extra `auth_user` query per cart line
before the order is created. `payment_process` avoids this by selecting
`product__created_by`. Carts are small, so the cost is bounded. This is the
same per-row pattern as F-05.
**Suggested fix:** Have `unavailable_items` check sellers in one query, for
example by collecting `created_by_id`s and reading the active ids with a single
`User.objects.filter(pk__in=..., is_active=True)`. That keeps `cart.py`
unchanged as the spec requires.
**Resolution:**

### F-36 [P3] open - Unchecking `is_active` on the user change form skips the superuser and self-suspension guard

**File:** Puddle/moderation/admin.py:95-99
**Found:** 2026-10-23 by /audit independent (scope: current; lens: security, quality)
**Why it matters:** The spec's authorization rule says "Suspension never applies
to superusers or to the acting user", and `save_model` is meant to make
"editing the checkbox directly behave like the action". It does bump the
caches, but it doesn't enforce the guard: a staff user can deactivate a
superuser or lock themselves out from the change form. This isn't a new
privilege boundary, because stock `UserAdmin` already lets a staff user with
`change_user` edit `is_superuser`. It is a gap between the stated contract and
the two moderation paths.
**Suggested fix:** In `ModerationUserAdmin`, reject the change in a form
`clean()` or `get_readonly_fields` (make `is_active` read-only when the target
is a superuser or `request.user`). Otherwise, record in the spec that the guard
applies only to the bulk action.
**Resolution:**

### F-37 [P3] open - A paid buyer can no longer reach or finish "Rate seller" for a removed listing

**File:** Puddle/item/templates/item/detail.html:28 and :77, Puddle/review/views.py:54
**Found:** 2026-10-23 by /audit independent (scope: current; lens: quality)
**Why it matters:** The spec's notes say "A paid buyer can still rate the seller
of a removed listing", and `review/views.py` intentionally still allows it. But
the only "Rate seller" link is on the item detail page, which now 404s for the
buyer once the listing is removed or its seller suspended. A buyer who already
has the review form open and submits it is redirected to `item:detail` and
lands on a 404 after a successful save. In practice the promised path exists
only by typing the URL, and it ends on an error page.
**Suggested fix:** Redirect `review:new` to a page the buyer can always see,
such as order history, when the item isn't visible, and add a rate link there.
Or narrow the spec note to say rating works server-side only.
**Resolution:**

### F-38 [P2] open - Dashboard listing grid now runs one category query per listing, against the spec's "don't add queries" rule

**File:** Puddle/dashboard/templates/dashboard/index.html:53, Puddle/core/templates/components/_item_card.html:12, Puddle/dashboard/views.py:22
**Found:** 2026-10-23 by /audit independent (scope: current; lens: performance)
**Why it matters:** 17c switched the My listings grid to the shared
`components/_item_card.html`. That card renders `{{ item.category.name }}`, but
the dashboard's cached `items` value is `Item.objects.filter(created_by=...)`
with no `select_related("category")`. The old dashboard markup never touched
`category`. Each card now lazily loads its category, on cold and warm cache
alike, because the pickled queryset never held the related row. A throwaway
in-memory probe through the test client measured 2 `item_category` queries for
2 listings and 8 for 8 listings, on both cold and warm `/dashboard/` loads.
The spec's notes say "`dashboard/index.html` receives `items` from the cache.
Don't add queries in the template or change the view." This is a confirmed
breach of that note, and it puts back the per-request database work that the
cache exists to avoid. The cost is bounded by one seller's listing count and
nothing renders wrongly, so this is P2, not P1. The spec's two instructions
(reuse the card, don't change the view) conflict as written.
**Suggested fix:** Amend the spec to allow a one-line view change,
`Item.objects.filter(created_by=request.user).select_related("category")`, so
the category is pickled with the cached value. Or add an opt-out to the card,
`{% include "components/_item_card.html" with hide_category=True %}` guarding
the category line, so the dashboard keeps zero added queries. Add an
`assertNumQueries` guard to `DashboardIndexTests` whichever way it goes.
**Resolution:**

### F-39 [P3] open - Sold-items tests never exercise the "Payout pending" fallback badge

**File:** Puddle/dashboard/tests.py:114-213, Puddle/dashboard/templates/dashboard/sold_items.html:60-62
**Found:** 2026-10-23 by /audit independent (scope: current; lens: tests)
**Why it matters:** The spec's payout contract has three badge outcomes:
`paid` maps to "Paid out" (success), `failed` to "Payout failed..." (danger),
and any other status to "Payout pending" (neutral). The fixtures create only
`PAID` and `FAILED` payouts, plus an order with no payout. The `{% else %}`
branch, the one that covers every in-flight and unknown status, is therefore
never rendered by a test. A typo in that label or badge class, or a reordered
`elif`, would pass the suite. The Done-when wording ("the right status badge")
is met for the paid case, so this is a small coverage gap, not a broken gate.
**Suggested fix:** Add one `SellerPayout` with a non-paid, non-failed status
(`SellerPayout.PENDING`, the model default) and assert
`<span class="badge badge-neutral">Payout pending</span>` with `html=True`.
**Resolution:**

### F-40 [P3] open - Conversation header and review Cancel link to an item page that 404s when the seller is suspended

**File:** Puddle/conversation/templates/conversation/detail.html:20, Puddle/review/templates/review/new.html:25, Puddle/item/views.py:176-179
**Found:** 2026-10-26 by /audit (scope: current; lens: quality)
**Why it matters:** The conversation header links the item name to
`item:detail` whenever `not item.is_removed`. But `item.detail` raises
`Http404` for any non-seller, non-staff viewer when `not item.is_visible`,
which is also false when the seller is suspended (`Item.is_visible` is
`not is_removed and created_by.is_active`). A buyer still chatting with a
suspended seller gets a live-looking link that lands on the 404 page. The
review form's new Cancel link has the same gap, plus the removed-listing case,
since `review:new` loads the item without a visibility filter (see F-37). The
old pages had no such links, so 17d introduced both. The spec wording
("unless `item.is_removed`") is followed exactly; the gap is in the spec.
**Suggested fix:** In `detail.html`, guard the link with `{% if item.is_visible %}`
and keep the "Listing removed" badge on `is_removed`. For the review Cancel,
link to `item:detail` only when `item.is_visible`, otherwise to
`orders:history`, ideally alongside the F-37 repair.
**Resolution:** Still open, confirmed 2026-10-26 by /audit independent (target `fa6fe6e`). `detail.html:20` guards the link only on `item.is_removed`, `Item.is_visible` (`item/models.py:45-47`) also requires `created_by.is_active`, and `item.views.detail` (`item/views.py:176-179`) raises `Http404` for other viewers when not visible. `review/new.html:25` links to `item:detail` unconditionally. P3 stands.

### F-41 [P3] open - Messages sent over the socket never bump `Conversation.modified_at`, so the new inbox date and order go stale

**File:** Puddle/conversation/consumers.py:82-87, Puddle/conversation/views.py:91, Puddle/conversation/templates/conversation/inbox.html:17
**Found:** 2026-10-26 by /audit (scope: current; lens: quality)
**Why it matters:** The fallback POST in `detail` calls `conversation.save()`,
which touches the `auto_now` `modified_at` that orders the inbox
(`Meta.ordering = ("-modified_at",)`) and that 17d now shows as each row's
`<time>`. `ChatConsumer.save_message` only creates the `ConversationMessage`.
`chat.js` sends over the socket whenever it is open, so the normal live path
leaves the inbox showing the date of the last POSTed message (or the creation
date) and sorting conversations by it. The spec saw this and deferred it to
`/fix` because consumer changes are out of scope for 17d. It's recorded here
so the deferral survives the context clear.
**Suggested fix:** In `save_message`, after creating the message, run
`await Conversation.objects.filter(pk=conversation.pk).aupdate(modified_at=timezone.now())`,
and add a consumer-level or service-level test once a test seam exists.
**Resolution:** Still open, confirmed 2026-10-26 by /audit independent (target `fa6fe6e`). `ChatConsumer.save_message` (`consumers.py:82-87`) only creates the message, while the `detail` POST path calls `conversation.save()` (`views.py:91`). Deferred by the spec; P3 stands.
