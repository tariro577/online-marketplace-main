# Feature: Discovery pages

**From build-plan:** feature 17b

**Status:** verified

**Branch:** feature/discovery-pages

## Goal

Rebuild the four discovery screens (home, browse, item detail, saved items) on
the Passage design system shipped in 17a, so a visitor can land, search,
filter, sort, page through listings, judge an item and its seller, and keep a
saved list, all in the editorial-warm look, responsive from 375px, keyboard
accessible, with AA contrast.

## Design reference

No mockup exists. The reference is the 17a system itself:

- Tokens and components in `Puddle/assets/css/input.css` (`paper`,
  `paper-raised`, `ink`, `muted`, `line`, `forest`, `coral`; `.btn-*`, `.card`,
  `.card-hover`, `.badge-*`, `.empty-state`, `.input`, `.select`, `.avatar`).
- The finished 17a screens: the app shell (`components/_nav.html`,
  `_mobile_nav.html`, `_footer.html`) and the Sell form
  (`item/templates/item/form.html`): `font-display` headings, `card` surfaces,
  `{% field %}` form fields.
- Overview UI/UX: paper surfaces, near-black ink, forest green, coral accent,
  Instrument Serif display + Inter UI, image-first cards, thin rules,
  restrained shadows.

The legacy look (`bg-gray-100` panels, teal and yellow buttons, `text-gray-*`)
must not appear on any page this feature touches.

## In scope

1. **Shared item card** (`components/_item_card.html`): square image with
   `alt` = item name, name (one line, truncated), price via the `money` filter,
   category name, and a `Sold` badge when `item.is_sold`. The whole card is one
   link to the detail page. Used by home, browse, related items, and saved
   items.
2. **Home landing** (`/`):
   - Hero: display-serif headline "Good things, moving on.", one line of
     supporting copy, a search form (`GET /items/`, `query`), and two actions:
     Browse all (`btn-primary`) and Start selling (`btn-secondary`, to
     `item:new`).
   - Shop by category: one tile per category linking to
     `/items/?category=<id>`, showing its count of available (unsold) items,
     correctly pluralized ("1 item", "2 items"). Counts come from one annotated
     query, not one query per category. Section hidden when there are no
     categories.
   - Latest listings: the 6 newest available items (`-created_at`) as cards,
     plus a "View all" link to browse. Empty state when there are none, with a
     Start selling action.
   - How it works: three short steps describing shipped features (list an
     item, chat with the buyer or seller, pay and get paid through Stripe).
3. **Browse** (`/items/`), one `GET` form with:
   - `query` keyword (name or description, case-insensitive, as today).
   - `category` (select, "All categories" by default).
   - `min_price` / `max_price` (optional, decimal, 0 or more, 2 places).
   - `sort`: `newest` (default), `price_asc`, `price_desc`.
   - An Apply button and a Clear all link (to bare `/items/`).
   - 12 items per page, Previous / Next links and "Page X of Y", every link
     keeping the other active parameters.
   - A result count ("1 item", "14 items") and one removable chip per active
     filter (keyword, category, price range); each chip links to the same URL
     without that filter and without `page`.
   - Layout: filter sidebar at `lg`; below `lg`, a collapsible `<details>`
     Filters panel above the grid whose summary shows the active filter count.
   - Grid: 2 columns at 375px, 3 at `md`, 4 at `xl`.
4. **Item detail** (`/items/<id>/`):
   - Two columns at `md` and up (image left, info right), stacked below.
   - Info: category (links to browse filtered by it), `font-display` title,
     price via `money`, `Sold` badge when sold, and description rendered with
     `linebreaksbr`.
   - **Seller card**: initials avatar, username, rating (average to 1 decimal
     with review count, pluralized, or "No reviews yet"), "Member since
     <Month Year>" from `date_joined`, and the seller's count of available
     listings.
   - Action area, exactly one branch:
     - Owner: "This is your listing" with Edit (`btn-secondary`) and Delete
       (`btn-danger`). Delete keeps its current link and method; see Notes.
     - Sold item (non-owner): a sold notice and no cart form.
     - Seller not accepting payments: the existing notice, no cart form.
     - Otherwise: quantity select plus Add to cart (`btn-primary`).
     - For every non-owner: Message seller (`btn-secondary`); Save / Saved
       toggle for signed-in users with `aria-pressed`; Rate seller link or
       "You rated this seller: N/5", under the same rule as today.
   - "More in <category>": up to 3 related item cards, hidden when empty.
5. **Saved items** (`/favorites/`):
   - `font-display` heading "Saved items", the shared card grid, and a Remove
     button per card. Sold items show the `Sold` badge from the card.
   - Empty state with a Browse items action.
   - Removing returns to `/favorites/` with an info toast "Removed from saved
     items." Saving from item detail returns to the detail page with a success
     toast "Saved." These use the existing `_messages.html` toasts.

## Out of scope

- Auth, cart, checkout, payment result, orders, dashboard, sold items (17c).
- Inbox and chat, notifications, reviews pages, 404/500, seed data,
  screenshots, README (17d).
- Save hearts on browse or home cards (decided: detail and saved pages only).
- Changing `Item.price` from `FloatField`, or any migration.
- Changing who may view, buy, edit, delete, save, or review anything.
- Fixing F-30 tokens (`.btn-accent`, placeholder contrast, `.badge-warning`)
  or F-31 hardcoded home links. This feature must not use `.btn-accent` or
  `.badge-warning` for text.
- The item delete view accepting `GET` (see Notes).
- Updating the stale Styling section of `coding-standards.md`.

## Build loop

`workflow.stepReview` is `feature`: build the steps in order, check each box
when its Done when passes, and present one review packet at the end.
`workflow.checkpointCommits` is `disabled`: no per-step commits. `/complete`
makes the single feature commit.

## Build steps

- [x] **1. Shared item card and home landing.**
  - Add `components/_item_card.html` (In scope 1).
  - `core.views.index`: available items ordered `-created_at`, first 6, with
    `select_related("category")`; categories annotated with
    `Count("items", filter=Q(items__is_sold=False))`.
  - Rewrite `core/templates/core/index.html` (In scope 2) with balanced markup.
  - **Done when:** test-client `GET /` returns 200; every card `<img>` has a
    non-empty `alt`; category tiles link to `/items/?category=<id>` with
    correct pluralized counts; the page source has no `bg-gray`, `teal`, or
    `href="#"`; the item-card and category queries do not grow with the number
    of categories or items (checked with `CaptureQueriesContext`).

- [x] **2. Browse filter form and view logic.**
  - Add `BrowseFilterForm(forms.Form)` to `item/forms.py`: `query` (CharField,
    optional, stripped), `category` (`ModelChoiceField`, optional), `min_price`
    and `max_price` (`DecimalField`, optional, `min_value=0`, `max_digits=10`,
    `decimal_places=2`), `sort` (`ChoiceField`, optional). `clean()` adds a
    `max_price` error "Max price must be at least the min price." when both
    are set and min > max. Style it the same way the item forms are styled.
  - `item.views.items`: bind the form to `request.GET` and call `is_valid()`.
    Apply only valid values from `cleaned_data`: a missing or invalid filter is
    treated as unset, and sort falls back to `newest`. Keep `is_sold=False` and
    the signed-in user's own-listing exclusion. Orderings: `newest` =
    `-created_at, -id`; `price_asc` = `price, -created_at`; `price_desc` =
    `-price, -created_at`. Price bounds use `price__gte` / `price__lte`.
  - Cache the evaluated list (`select_related("category")`) under the
    versioned key with every normalized input: version, query, category id or
    0, min, max, sort, user id. Paginate the list with
    `Paginator(..., 12).get_page(request.GET.get("page"))`.
  - Context: `form`, `page_obj`, `result_count`, `active_filters` (label plus
    removal URL per active filter), `categories`.
  - **Done when:** test-client probes return 200 for `?category=abc`,
    `?min_price=x`, `?sort=bogus`, `?page=0`, `?page=999` (none returns 500);
    `?min_price=50&max_price=10` shows the max-price error and still lists
    results with no price filter; each sort orders by its rule; a seeded set of
    13 items yields 12 on page 1 and 1 on page 2; a signed-in seller never sees
    their own items; sold items never appear.

- [x] **3. Browse template.**
  - Rewrite `item/templates/item/items.html` (In scope 3) with `{% field %}`
    fields, the active-filter chips, result count, card grid, pagination, and
    an empty state ("No items match these filters" with Clear all).
  - Pagination and chip links are built from the current query string with the
    changed key replaced (Django 5.1 `{% querystring %}`; confirm the installed
    version first, and if it is older add an equivalent tag to
    `core/templatetags/ui.py`).
  - `static_src/js/app.js`: the outside-click and Escape handlers skip
    `details[data-persist]`, so the mobile Filters panel stays open while it is
    used. Mark that panel `data-persist`.
  - **Done when:** at 375px the Filters panel opens, stays open while fields
    are used, and the page has no horizontal scroll; at 1280px the sidebar
    shows; Previous / Next and chip links keep the other parameters; the empty
    state renders for a query with no matches.

- [x] **4. Item detail and seller card.**
  - `item.views.detail`: add `seller_listing_count` (seller's unsold items) to
    the context; related items get `select_related("category")`. Keep every
    existing rule (`can_review`, `existing_review`, `is_favorited`,
    `seller_can_accept_payments`) unchanged.
  - Rewrite `item/templates/item/detail.html` (In scope 4). Style the cart
    quantity select with `.select`; check `cart/forms.py` and reuse the
    project's existing form styling mechanism if it has one.
  - **Done when:** test-client renders return 200 for each action branch
    (owner, sold, seller not accepting payments, buyer, anonymous), each
    showing only its own controls; the seller card shows rating text, member
    since, and listing count; a description containing `<script>` renders
    escaped; Related is hidden when there are no related items.

- [x] **5. Saved items and favorite toggle.**
  - `favorite.views.toggle`: after the change, add the success or info message
    from In scope 5, then redirect to `request.POST["next"]` when
    `url_has_allowed_host_and_scheme(next, allowed_hosts={request.get_host()},
    require_https=request.is_secure())`, else to the item detail page.
    Ownership 404 and `@require_POST` stay.
  - Saved list: queryset adds `item__category` to `select_related`. Rewrite
    `favorite/templates/favorite/list.html` (In scope 5); each Remove form
    posts `next` = `{% url 'favorite:list' %}`.
  - Detail Save toggle posts no `next` (falls back to detail).
  - **Done when:** removing from `/favorites/` redirects to `/favorites/` with
    the toast; saving from detail redirects to detail with "Saved."; a `next`
    of `https://evil.example/` redirects to the item detail page instead; the
    empty state renders for a user with no favorites; another user's favorites
    are never listed.

- [x] **6. Compile CSS and verify across widths.**
  - `npm run build:css`, commit-ready `Puddle/static_src/css/app.css`, then
    `python manage.py collectstatic --noinput` in the web container so Nginx
    serves it.
  - **Done when:** `python manage.py check` passes; Playwright screenshots of
    home, browse (with and without filters), detail (buyer and owner), and
    saved items at 375, 768, and 1280px show the new design with no horizontal
    scroll; every interactive control on these pages is reachable by Tab with a
    visible focus ring; the browser console shows no errors on these pages.

## Files / areas

- `Puddle/core/views.py` (`index`), `Puddle/core/templates/core/index.html`
- `Puddle/core/templates/components/_item_card.html` (new)
- `Puddle/core/templatetags/ui.py` (only if `{% querystring %}` is missing)
- `Puddle/item/forms.py` (`BrowseFilterForm`), `Puddle/item/views.py`
  (`items`, `detail`)
- `Puddle/item/templates/item/items.html`, `Puddle/item/templates/item/detail.html`
- `Puddle/favorite/views.py`, `Puddle/favorite/templates/favorite/list.html`
- `Puddle/static_src/js/app.js`
- `Puddle/static_src/css/app.css` (compiled output of
  `Puddle/assets/css/input.css`)

## Data / contracts

- No model or migration changes.
- Browse query parameters (all optional, all `GET`):

  | Param | Type | Invalid value |
  | --- | --- | --- |
  | `query` | string, stripped | n/a |
  | `category` | existing `Category` id | ignored |
  | `min_price` | decimal 0 or more, 2 places | ignored, field error shown |
  | `max_price` | decimal 0 or more, 2 places, at least `min_price` | ignored, field error shown |
  | `sort` | `newest` / `price_asc` / `price_desc` | `newest` |
  | `page` | positive integer | `Paginator.get_page` (first or last page) |

- Page size is 12. Home shows 6 latest.
- The `/items/?query=` URL used by the nav search keeps working unchanged.
- `favorite:toggle` accepts an optional `next` POST field, honored only for
  same-host URLs.
- Authorization is unchanged: browse excludes the signed-in user's own items;
  the saved list is scoped to `request.user`; toggling your own item is 404;
  owner controls render only for `request.user == item.created_by`, and the
  edit and delete views keep enforcing `created_by=request.user`.
- User-controlled text (item name, description, category name, username,
  `query`) is rendered through Django autoescaping only. No `|safe`,
  no `mark_safe`.

## Testing

No test runner is declared (build-plan item 15), so there are no committed
tests. Evidence comes from:

- `python manage.py check` in the web container.
- Scratch test-client probes against a test database (in the web container,
  `secure=True` because prod settings redirect HTTP), as listed in each step.
- Playwright screenshots, keyboard, and console checks against the running
  Docker stack at `https://127.0.0.1/` (step 6). If the stack is down, stop and
  ask the user to start it rather than starting a server.

## Notes for the AI

- `coding-standards.md` Styling still describes the pre-17a CDN and teal look.
  The overview and 17a's compiled Tailwind v4 tokens supersede it; do not
  follow that section.
- Tailwind only emits classes it finds in `@source` files, so rebuild
  `app.css` after template changes; without `collectstatic` the container
  still serves the old CSS.
- Use the `money` and `initials` filters from `core/templatetags/ui.py`
  (`{% load ui %}`) rather than formatting prices or initials inline.
- Use `{% url %}` for every new link (F-31 records the existing hardcoded `/`
  links; do not add more).
- The item `delete` view deletes on `GET`. This feature keeps the Delete
  control as a link so behavior does not change; report it in the final
  handoff as a candidate `/fix` (destructive `GET`, CSRF-reachable).
- If step 4 shows that `cart_add` accepts a sold item, record it in the
  handoff and do not fix it here.
- Do not use em dashes in new copy.

## Independent review

**Status:** passed
**Target commit:** 0863fdb79d18e8eef8fa838979bbd9fcdfe697a4
**Base commit:** 1af1283ee538963e41e2259cfdabacc073bb574b
**Base ref:** main
**Spec hash:** 7b98181b3e8142189d9fadfe99e2b78e78f74a8dbfd69a390b95d38af051c8e2
**Prepared by:** claude
**Builder model:** claude-opus-5-5
**Requested reviewer:** claude
**Requested model:** claude-opus-5-5
**Requested execution:** automatic
**Requested at:** 2026-10-23T22:04:35Z
**Workflow:** regular
**Check required:** no
**Reviewer adapter:** claude
**Reviewer model:** claude-opus-5-5
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Reviewed at:** 2026-10-23T22:10:00Z
**Scope:** current
**Lenses:** quality, security, performance, tests
**Verdict:** passed
**Check result:** not-required

## Commands

- `git rev-parse HEAD`, `git merge-base main HEAD`, `shasum -a 256 blueprint/context/current-feature.md`, `git status --porcelain --untracked-files=all`: pass (HEAD, merge base, and spec hash match the request; only `blueprint/context/review.md` differed)
- `git diff 1af1283..0863fdb` over all 12 code and template files: reviewed in full
- `docker exec online-marketplace-web-1 sh -c "cd /code/Puddle && python manage.py check"`: pass (no issues; container code at target `0863fdb`)
- Read-only `manage.py shell` probe of `BrowseFilterForm` and `url_has_allowed_host_and_scheme` (no DB writes, no view, cache, or session calls): pass
- `grep` of compiled `Puddle/static_src/css/app.css` for new utility classes: pass (all sampled classes present, file equals target)
- Unit test runner: unavailable (none configured)
- Lint / formatter: unavailable (none configured)
- Verify command: unavailable (none configured)

## Evidence

- Favorite `next`: `https://evil.example/`, `//evil.example/`, `/\evil.example`, `javascript:` and `http://` (with `require_https=True`) rejected; `/favorites/` accepted; fallback redirects to item detail; `@login_required`, `@require_POST`, and the own-item 404 unchanged (`Puddle/favorite/views.py`)
- Browse form: `category=abc`, `category=999999`, and `sort=bogus` are dropped silently; `min_price=x`, `-1`, `NaN`, and `12.345` are rejected with field errors; `min_price=50&max_price=10` drops both bounds and shows the max-price error; `query` is stripped
- Cache key: every normalized input is in the key (version, query, category id or 0, min, max, sort, user id), and parsing it from the right is unambiguous, so different filters or users cannot produce the same key. The `is None` miss test now also caches empty results
- Authorization: own-listing exclusion kept for signed-in users; saved list built from `request.user.favorites`; owner controls gated on `request.user == item.created_by`; edit and delete views unchanged
- Escaping: no `|safe`, `mark_safe`, or `autoescape` in touched files; chip labels, `aria-label`s, and the description (`linebreaksbr`) go through autoescaping
- Queries: home uses one annotated `Count(filter=Q(items__is_sold=False))` plus `select_related("category")`; browse, related, and saved cards all `select_related("category")`; detail adds one `count()`
- Spec contract: no legacy `bg-gray`, `teal`, `yellow`, or `text-gray` classes, no `href="#"`, no `.btn-accent` or `.badge-warning`, and no em dashes in the touched files; Django 5.1.4 provides `{% querystring %}`; mobile and desktop filter ids do not collide

## Findings

- F-33 [P3] open: Browse reads a cached `categories` list it never renders and binds the filter form twice (`Puddle/item/views.py:133-136`, `:147`)
- No P0 or P1 findings

## Remaining risk

- No unit test runner is configured, so the spec's test-client probes (status codes, pagination, sort order, query counts) were not re-run by this review
- No lint or formatter is configured
- No Verify command or CI is configured
- Check was not required and was not run. No browser or Playwright evidence was produced for 375/768/1280 layouts, keyboard focus order, focus-ring visibility, or console errors
- Browse caches the whole filtered list per (filters, user) key for 300 seconds, as the spec requires. The size of each cache entry grows with the catalog, and the number of keys is unbounded because it depends on the query text. Not profiled
- Pre-existing items carried in the ledger and not changed by this delta: F-01 (sold-item cache invalidation in the webhook) and F-30 (token contrast)
