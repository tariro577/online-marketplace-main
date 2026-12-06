# Feature: Commerce and account pages

**From build-plan:** feature 17c

**Branch:** feature/commerce-and-account-pages

**Status:** verified

## Goal

Move every commerce and account screen onto the Passage editorial-warm system
that 17a and 17b established. That covers auth, cart, checkout, payment pay,
success and cancel, my orders, the seller dashboard, and sold items. Each page
must be responsive from 375px with no horizontal scroll, usable from the
keyboard, AA contrast, and free of the old AliZon gray and teal classes. This is
a presentation pass. Money rules, querysets, permissions, and the order and
payment flow stay as they are.

## In scope

- **Auth:** `core/login.html`, `core/signup.html`, and `core/logout.html` are
  already on Passage tokens and the `{% field %}` component from 17a. Align their
  headings to the shared type scale (`font-display text-h2 md:text-h1`, as
  `favorite/list.html` uses) and change nothing structural.
- **Cart** (`cart/detail.html`): rebuild it as a stacked line-item list with an
  order-summary panel, not a table. Each line shows a thumbnail, a name linked
  to the item, unit price, a labelled quantity select with an Update button, a
  Remove button, and the line total. The summary shows the total, a Checkout
  button (`btn-accent`), and Continue shopping (`btn-secondary`). Use an
  `.empty-state` when the cart is empty. Show all money with `|money`.
- **Checkout** (`orders/order/create.html`): already refreshed in 17a. Align
  only the heading scale.
- **Pay** (`payment/process.html`): show an order summary (order number, lines
  with thumbnail, quantity × unit price and line cost, total) and one Pay button
  (`btn-accent`). Show `payment_error` as a `role="alert"` danger block above the
  summary.
- **Payment result pages** (`payment/completed.html`, `payment/canceled.html`):
  centred Passage result panels, with no `min-h-screen` wrapper.
  - Completed: "Thanks, your payment went through." Then say the order will show
    as Paid in My orders once Stripe confirms it, because the webhook can lag.
    Actions: View my orders (`orders:history`) and Continue browsing
    (`item:items`).
  - Canceled: replace the misleading "There was a problem processing your
    payment" copy. Say that checkout was canceled, no payment was taken, and the
    order is saved as unpaid. Actions: Return to payment (`payment:process`),
    shown only when `request.session.order_id` is set, and Continue browsing.
- **My orders** (`orders/order/history.html`): one card (`article`) per order
  with an `h2` "Order #id", the date, and a status badge (`badge-success` Paid,
  `badge-neutral` Pending). Each line reads "name, qty × unit price" with the
  line cost (`get_cost`). The card ends with the total. Use an `.empty-state`
  with a Browse items action.
- **Seller dashboard** (`dashboard/index.html`):
  - Add a page `h1` "Dashboard" with actions: New listing (`item:new`) and Sold
    items (`dashboard:sold_items`).
  - The Payouts card keeps its three existing states: active, setup started but
    unfinished, and not connected. It keeps the same POST forms and copy, with a
    status badge.
  - The My listings grid reuses `components/_item_card.html`, with an
    `.empty-state` linking to New listing.
  - My reviews shows the rating summary (decorative `aria-hidden` star plus a
    text value), the review list, and an empty state.
- **Shared card** (`components/_item_card.html`): add a "Removed by moderators"
  `badge-danger` when `item.is_removed`. Discovery querysets already exclude
  removed items, so only the dashboard can trigger it.
- **Sold items** (`dashboard/sold_items.html`):
  - Use the same order-card pattern as My orders, plus the existing payout
    breakdown (gross, platform fee (10%), net) with `|money`.
  - Add a payout status badge: `badge-success` "Paid out", `badge-danger`
    "Payout failed, we're looking into it", and `badge-neutral` "Payout pending".
    With no payout, show "—" plus an sr-only "No payout yet".
  - Add a back link to the dashboard and an `.empty-state`.
- **Cart quantity accessibility:** give each row's form a unique `auto_id` in
  `cart_detail` so the quantity selects don't share `id_quantity`, and label
  each one "Quantity for <item name>".
- Rebuild `static_src/css/app.css` with `npm run build:css` after template
  changes and commit the compiled file.
- Add render tests for these views (see Testing).

## Out of scope

- Inbox and chat, notifications, the review form, 404/500 pages, seed data,
  screenshots, and the README. Those are 17d.
- The home, browse, item detail, and favorites pages (17b), and the item
  create and edit form.
- `orders/order/created.html`. No view renders it, because `order_create`
  redirects to `payment:process`. Leave it untouched. Deleting it is a separate
  `/fix`.
- Changes to querysets, caching, money math, `PLATFORM_FEE_PERCENT`, Stripe
  calls, webhook behavior, `login_required` coverage, or URLs.
- A pay action on My orders for unpaid orders. That would be a new flow.
- JavaScript loading or disabled-on-submit behavior. Every form stays a plain
  server POST.
- Updating the stale Styling section of `coding-standards.md`. See Notes.

## Build loop

`workflow.stepReview` is `feature` and `checkpointCommits` is `disabled`.
Implement every step in order and keep the project working after each one, then
hand over one review packet at the end. Do not create checkpoint commits.
`/complete` creates the final feature commit.

## Build steps

- [x] **1. Cart page.** Rebuild `cart/templates/cart/detail.html` as described
  in scope. In `cart/views.py` `cart_detail`, build each form with
  `CartAddItemForm(initial=..., auto_id=f"cart_{item_id}_%s")`, where `item_id`
  is the line's item id. Field names and the POST contract stay the same. Use an
  sr-only label `for` the select's `id_for_label`, and give Remove an
  `aria-label` ("Remove <name> from cart"). Lines stack at 375px. At `lg`, the
  summary sits in a sticky side column, matching `orders/order/create.html`. Add
  the cart view tests.
  **Done when:** the cart test class passes. An empty cart shows the empty state
  and no Checkout. A filled cart shows each line and the total with `$x.xx`
  formatting, and every quantity select has a unique id and its own label.
- [x] **2. Pay and result pages.** Rebuild `payment/process.html`,
  `completed.html`, and `canceled.html` as described in scope, and align the
  heading scale in `orders/order/create.html`. Add the payment page tests.
  **Done when:** the payment page tests pass.
  - GET of process with `order_id` in the session renders the order lines and
    the total.
  - POST with a removed listing renders the `role="alert"` error and calls no
    Stripe API (patched to assert it wasn't called).
  - Canceled shows Return to payment only when the session holds `order_id`.
- [x] **3. My orders.** Rebuild `orders/order/history.html` as described in
  scope. Add the history tests.
  **Done when:** the tests pass. The empty state renders for a user with no
  orders, Paid and Pending badges render for the right orders, and another
  user's order never appears.
- [x] **4. Seller dashboard.** Rebuild `dashboard/index.html` and add the
  removed badge to `components/_item_card.html`. Do not touch
  `dashboard/views.py`; its cached `items` value stays as it is. Add the
  dashboard tests, and call `cache.clear()` in `setUp` because the view caches
  per user.
  **Done when:** the tests pass.
  - Each payout state renders its button text: "Connect Stripe to get paid",
    "Finish Stripe setup", or "Open Stripe dashboard".
  - The empty listings state renders for a new seller, and a removed listing
    shows its badge.
  - "No reviews yet" renders, and so does an existing review.
- [x] **5. Sold items.** Rebuild `dashboard/sold_items.html` as described in
  scope. Add the sold-items tests.
  **Done when:** the tests pass.
  - A paid order with a `SellerPayout` shows gross, fee, and net as `$x.xx`
    with the right status badge, and an order without a payout shows "No payout
    yet".
  - With two sellers in one order, only the requesting seller's lines and payout
    amounts render.
  - The empty state renders for a seller with no sales.
- [x] **6. Auth alignment and final sweep.** Align the login, signup, and logout
  headings. Then:
  - `grep` the 17c templates for `gray-`, `teal-`, `red-`, `green-`, `bg-white`,
    and `min-h-screen`, and expect no matches.
  - Run `npm run build:css` and confirm `app.css` changed only by adding or
    removing utilities.
  - Run the full Test command.
  - Manually check every 17c page at 375px and at desktop width against the dev
    server, using Tab to reach every action.

  **Done when:** the grep is clean, the full suite passes (27 baseline tests
  plus the new ones), and the manual check is reported as run or explicitly not
  run.

## Files / areas

- `Puddle/cart/templates/cart/detail.html`, `Puddle/cart/views.py` (`auto_id` only)
- `Puddle/orders/templates/orders/order/create.html` (heading only),
  `Puddle/orders/templates/orders/order/history.html`
- `Puddle/payment/templates/payment/process.html`, `completed.html`, `canceled.html`
- `Puddle/dashboard/templates/dashboard/index.html`, `sold_items.html`
- `Puddle/core/templates/components/_item_card.html` (removed badge)
- `Puddle/core/templates/core/login.html`, `signup.html`, `logout.html` (headings)
- `Puddle/static_src/css/app.css` (compiled output of `Puddle/assets/css/input.css`)
- Tests: `Puddle/cart/tests.py`, `Puddle/orders/tests.py`,
  `Puddle/payment/tests.py`, and `Puddle/dashboard/tests.py`, which is an empty
  stub today

## Data / contracts

- No model, migration, URL, form-field, or view-context changes. The only Python
  change is `auto_id` in `cart_detail`, which changes `id` attributes only.
  `name` attributes and the `cart_add` POST contract (`quantity`, `override`)
  stay as they are.
- Show all displayed money with the existing `|money` filter from `{% load ui %}`
  (`$1,234.50`, or "—" for empty values). That applies to `Item.price` (float),
  `OrderItem.price` and `get_cost` (Decimal), `get_total_cost` and
  `get_total_price`, and the `SellerPayout.*_dollars` values.
- The platform-fee label stays the literal "Platform fee (10%)", as it is today.
- Payout status mapping: `paid` → "Paid out" (success), `failed` → "Payout
  failed, we're looking into it" (danger), any other status → "Payout pending"
  (neutral), and no payout → "—" with "No payout yet" for screen readers.
- Order status: `order.paid` → "Paid" (success), otherwise "Pending" (neutral).

## Testing

The Test command is declared in `AGENTS.md`. The baseline run on main through
Docker was **27 tests, OK**. These are focused `TestCase` render tests, using
`self.client` with `force_login` and patching Stripe and Celery as the existing
suites do:

- `cart/tests.py`: an empty-cart state, filled lines with the formatted total,
  and unique quantity ids and labels.
- `payment/tests.py`: process GET, the process POST error path with Stripe
  patched and asserted not called, completed, and canceled with and without
  `order_id` in the session.
- `orders/tests.py`: the history empty state, Paid and Pending badges, and
  other-user isolation.
- `dashboard/tests.py`: the three payout states, the empty and removed listing
  states, and reviews empty and present. For sold items: the payout breakdown,
  no payout, the two-seller isolation, and the empty state.

Assert on visible text and key attributes. Don't snapshot whole HTML. No browser
test harness is declared, so the responsive, keyboard, and visual checks in
step 6 are manual against the dev server and must be reported as run or not
run.

## Notes for the AI

- The Styling section of `blueprint/context/coding-standards.md` is stale. It
  still describes the CDN Tailwind script and teal accents. The repository and
  the overview are the truth: compiled Tailwind v4 from
  `Puddle/assets/css/input.css`, Passage tokens, and the component classes
  (`btn*`, `card`, `badge*`, `empty-state`, `input` and `select`). Follow them.
  Flag the standards update in the review handoff.
- Template output must stay autoescaped. Don't use `|safe` on item names, review
  comments, usernames, or error strings.
- Don't use `badge-warning` or `text-warning` for text. `#b7791f` on paper is
  about 3.4:1 contrast, which fails AA. Use `badge-neutral` for pending states.
- Copy the patterns from refreshed pages: `favorite/list.html` for the heading
  and empty state, and `orders/order/create.html` for the card and sticky aside.
  Use `alt="{{ name }}"` on thumbnails, and `object-contain p-*` when
  `item.image` is empty, as `_item_card.html` does.
- Messages from `order_create` and the Connect views reach the user through
  `components/_messages.html` in `base.html`. Don't duplicate them in page
  templates.
- `dashboard/index.html` receives `items` from the cache. Don't add queries in
  the template or change the view.
- The sold-items isolation relies on the view's `Prefetch` querysets
  (`order.items.all` and `order.my_payouts`). Keep those exact accessors. Never
  use `order.payouts.all` or an unfiltered relation.
- Run `npm run build:css` from the repository root before testing visually;
  `node_modules` is installed.

## Open questions

None blocking. One choice is recorded and easy to reverse: the canceled page
offers "Return to payment" only while the session still holds `order_id`.

## Independent review

**Status:** passed
**Target commit:** 968e842972faa48ad260d79acdfdb2c0f0119550
**Base commit:** cce42a5dc71aba5401fd03cc321131cd07c41675
**Base ref:** origin/main
**Spec hash:** 3eaa0120c746439457c61bcf5690ab9b364bacdd3a974c23526c60c8388e3198
**Prepared by:** claude
**Builder model:** claude-opus-5-5
**Requested reviewer:** claude
**Requested model:** runtime default (exact model not known until reviewer starts)
**Requested execution:** automatic
**Requested at:** 2026-10-23T23:04:46Z
**Workflow:** regular
**Check required:** no
**Reviewer adapter:** claude
**Reviewer model:** claude-opus-5-5
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Reviewed at:** 2026-10-23T23:10:20Z
**Scope:** current
**Lenses:** quality, security, performance, tests
**Verdict:** passed
**Check result:** not-required

## Commands

- `git rev-parse HEAD`: pass (equals Target commit)
- `git merge-base origin/main HEAD`: pass (equals Base commit)
- `shasum -a 256 blueprint/context/current-feature.md`: pass (equals Spec hash)
- `git status --short`: pass (only `blueprint/context/review.md` modified)
- `docker-compose run --rm --no-deps -e DJANGO_SETTINGS_MODULE=django_project.settings.test -w /code/Puddle web python manage.py test`: pass (49 tests, OK)
- Legacy-class and unsafe-output grep over the 12 17c templates (`gray-|teal-|red-|green-|bg-white|min-h-screen|\|safe|autoescape|badge-warning|text-warning|payouts\.all`): pass (no matches)
- Throwaway in-memory dashboard query-count probe (scratchpad script, test settings, no repo writes): pass (ran); it confirmed F-38
- Verify, lint, and browser test commands: unavailable (none declared)

## Evidence

- Full `cce42a5..968e842` delta reviewed: 12 templates, `cart/views.py`, compiled `app.css`, four test modules, and the spec.
- Sold-items isolation: `sold_items.html` reads only `order.items.all` and `order.my_payouts.0`, both from the view's seller-filtered `Prefetch`. There is no `order.payouts` access. `test_each_seller_sees_only_their_own_lines_and_payout` asserts both directions.
- Autoescaping: the delta adds no `|safe`, `mark_safe`, or `autoescape off`. Item names, review comments, usernames, and `payment_error` all render through default escaping.
- Payment process: the form posts to `payment:process` with `{% csrf_token %}`. `payment_error` renders in a `role="alert"` block above the summary. The POST error test patches `stripe.checkout.Session.create` and asserts it was not called.
- Cart `auto_id`: only `id` attributes change (`cart_<id>_quantity`). `name="quantity"` and `name="override"` are unchanged and asserted (count=2). Each select has its own sr-only `<label for>`. The Update and Remove `aria-label`s contain the visible text.
- Contrast, measured with WCAG math: badge-success 5.17:1, badge-danger 4.84:1, badge-neutral 4.77:1, and muted on paper-raised 5.07:1, all AA. `btn-accent` (paper on coral) is 3.24:1, which is the existing F-30.
- Dashboard: same POST forms and copy for all three payout states. The star is `aria-hidden` with text and sr-only equivalents. The moderation removal path already invalidates `user_<id>_all_items`.
- Compiled CSS: the rule-level diff shows only utility additions and removals. One added utility, `text-warning`, comes from Tailwind's automatic scan of the spec markdown. No template uses it.
- Done-when coverage: every listed behaviour has an asserting test except the "Payout pending" fallback badge (F-39).

## Findings

- F-38 [P2] open: the dashboard listing grid runs one category query per listing, against the spec's "don't add queries" rule
- F-39 [P3] open: sold-items tests never exercise the "Payout pending" fallback badge
- Updated, still open: F-05 (P3), F-09 (P3), F-15 (P3), and F-30 (P2, now also covering the cart Checkout and Pay now buttons)
- No P0 or P1 finding is open or fixed

## Remaining risk

- No Verify command is declared: unavailable.
- No lint or formatter is configured: unavailable.
- No browser test harness is declared: unavailable. The responsive (375px), keyboard, and visual checks in step 6 were not independently verified here.
- Check was not required and was not run, so there is no running-app evidence beyond the Django test client.
- F-30: the `btn-accent` Checkout and Pay now buttons miss AA contrast, which conflicts with the spec's AA goal. It is P2 and does not block, but it remains on the 17c money actions.
- The Styling section of `coding-standards.md` is still stale (CDN Tailwind, teal accent), as the spec notes.
- Tailwind's automatic source detection scans `blueprint/` markdown, so spec text can add utilities to `app.css`, such as `text-warning` here.
