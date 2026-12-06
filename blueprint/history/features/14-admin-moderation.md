# Feature: Admin moderation

**From build-plan:** feature 14

**Branch:** `feature/admin-moderation`

**Status:** verified

## Goal

Give Passage staff a way to act on bad listings and bad actors. Signed-in users
can report a listing, and staff review those reports in Django admin. From there
staff can soft-remove a listing (hidden from buyers, but kept for orders, payouts,
and reviews) or suspend a user account (login blocked, sessions and chat ended,
and their listings hidden). Every staff action can be undone.

## In scope

- **User reports.** A signed-in user who doesn't own a listing can report it with
  a short free-text reason. A user can have only one open report per listing.
- **Soft removal.** Staff remove or restore listings from Django admin. A removed
  listing keeps its database row, and every buyer-facing surface hides it.
- **Suspension.** Staff suspend or reinstate users from Django admin with
  `is_active`. A suspended user can't log in, their existing session and any open
  chat socket stop working, and their listings are hidden from buyers.
- **One visibility rule.** A listing is *visible* when it is not removed and its
  seller is active. Home, browse, related items, seller listing count, item
  detail, favorites, add to cart, save/unsave, new conversation, order creation,
  and payment all use that rule.
- **Seller and staff context.** A seller still sees their removed listing on the
  dashboard and its detail page, with a "removed by moderators" notice. Staff can
  open any listing's detail page and see why it's hidden.
- **Audit.** Every admin moderation action writes a Django admin `LogEntry` (via
  `ModelAdmin.log_change`), and report resolution records who resolved it and
  when.

## Out of scope

- Custom staff pages outside `/admin/`, and any moderation dashboard.
- Emails or in-app notifications to sellers, reporters, or suspended users.
- An appeals flow, removal reasons shown to sellers, or a "your account is
  suspended" login message. Suspended users get Django's standard invalid-login
  error, because the default `ModelBackend` rejects inactive users before the
  form can tell them apart.
- Hard-deleting listings or users from moderation.
- Report categories, report rate limiting, and IP or email bans.
- Moderating reviews, chat messages, or user profiles. Reviews written by
  suspended users stay visible.
- Changing the Stripe webhook, refunds, or in-flight orders. A Checkout already
  paid for a listing removed mid-checkout still completes as today.
- Fixing the webhook's stale cache key names in `payment/webhooks.py:70-77`.
  They predate this feature; the browse cache's 5-minute TTL covers them.
- Restyling the dashboard (17c). This feature only adds a badge in its current
  markup.
- The test suite itself (feature 15).

## Build loop

`workflow.stepReview` is `feature` and `workflow.checkpointCommits` is
`disabled`. Build every step below in order without pausing for approval
between steps, keep the project working after each one, and then present one
review packet covering the whole feature. No checkpoint commits. `/complete`
creates the single feature commit.

## Build steps

- [x] **1. Data model and moderation app.**
  - Before editing, confirm how to run `manage.py` here. No local virtualenv has
    Django installed (`python` isn't on PATH, and `python3` has no `django`), so
    expect to use the Docker `web` service. Record the exact working command in
    the review packet.
  - `item/models.py`: add `is_removed` and `removed_at` to `Item` (see Data /
    contracts). Add an `ItemQuerySet` with `visible()`, exposed as
    `Item.objects = ItemQuerySet.as_manager()`, plus an `Item.is_visible`
    property that applies the same rule to one instance.
  - Create a new `moderation` app (`apps.py`, `models.py`, `admin.py`,
    `services.py`, `forms.py`, `views.py`, `urls.py`, `templates/moderation/`,
    `migrations/`, empty `tests.py`). It follows the "one app per bounded
    concern" standard. Add `ListingReport` to `moderation/models.py`.
  - Register `moderation.apps.ModerationConfig` in
    `django_project/settings/base.py` `INSTALLED_APPS`.
  - Generate migrations `item/0002_*` and `moderation/0001_initial`.
  - **Done when:** `manage.py check` passes, `makemigrations --check --dry-run`
    reports no changes, and `migrate` applies both migrations on local SQLite.
    Existing listings come out with `is_removed=False`.

- [x] **2. Hide non-visible listings everywhere buyers look.**
  - `core/views.py` `index`: use `Item.objects.visible()` for the latest six.
    Count only visible items in `available_count`
    (`items__is_removed=False, items__created_by__is_active=True`).
  - `item/views.py` `items`: start the queryset from `Item.objects.visible()`.
    The cache key already folds in `_items_cache_version()`.
  - `item/views.py` `detail`:
    - Base related items and `seller_listing_count` on `visible()`.
    - Change the related-items cache key to
      `f"item_{item.id}_related_items_{_items_cache_version()}"` so a version
      bump also clears related lists that contain a newly removed item.
    - Update the `cache.delete` in `edit` to the new key.
    - If `not item.is_visible`, raise `Http404` unless the viewer is the seller
      or `is_staff`.
  - `item/templates/item/detail.html`, when the listing isn't visible:
    - Show a notice. Removed: "This listing was removed by Passage moderators and
      is hidden from buyers." Seller suspended (staff view only): "This seller's
      account is suspended, so this listing is hidden from buyers."
    - Hide add to cart, message seller, save, report, and the seller's edit and
      delete buttons.
  - `item/views.py` `edit` and `delete`: if `item.is_removed`, add the error
    message "This listing was removed by moderators and can't be changed." and
    redirect to its detail page. Removed listings are kept as moderation
    evidence.
  - `favorite/views.py`:
    - `toggle`: look up with `Item.objects.visible()` so the call 404s for a
      non-visible item.
    - `saved_list`: filter to `item__is_removed=False,
      item__created_by__is_active=True`.
  - `cart/views.py` `cart_add` and `conversation/views.py` `new_conversation`:
    look up with `Item.objects.visible()` so they 404. Leave `cart_remove` alone
    so buyers can still clear an unavailable item from their cart.
  - `dashboard/templates/dashboard/index.html`: show a "Removed by moderators"
    badge on any card where `item.is_removed`.
  - **Done when:** after setting `is_removed=True` on a listing in the shell (or
    deactivating its seller), the listing is missing from home, browse, related
    items, and saved items. Its detail page, add to cart, save, and new
    conversation all return 404 for another user. The seller and a staff user
    still see its detail page with the right notice, and `manage.py check`
    passes.

- [x] **3. Checkout guard.**
  - Add `unavailable_items(items)` to `moderation/services.py`. It returns the
    items whose `is_visible` is false, in input order, mirroring
    `payment.services.unready_items`.
  - `orders/views.py` `order_create` POST: run this check before
    `unready_items`. On a hit, add the error message "Some listings in your cart
    are no longer available. Remove these items to check out: <names>." and
    redirect to `cart:cart_detail`.
  - `payment/views.py` `payment_process` POST: run the same check before
    `unready_items`. On a hit, render `payment/process.html` with the
    `payment_error` "Some listings in this order are no longer available, so it
    can't be paid: <names>."
  - **Done when:** a cart or unpaid order holding a removed listing can't create
    an order or start a Stripe Checkout Session and shows the matching message.
    A cart with only visible items checks out as before.

- [x] **4. Report a listing.**
  - `moderation/forms.py`: `ListingReportForm(forms.ModelForm)` with only
    `reason`, a `Textarea` with label "What's wrong with this listing?",
    required, `max_length=1000`, whitespace stripped.
  - `moderation/views.py` `report(request, item_pk)`:
    - Decorate with `@login_required`. Look up the item with
      `get_object_or_404(Item.objects.visible(), pk=item_pk)`, and raise `Http404`
      if the viewer is the seller.
    - If the user already has an open report on this item, on GET or POST, add
      the info message "You've already reported this listing. Our moderators
      will review it." and redirect to the detail page.
    - On a valid POST, set `reporter=request.user` and `item` on the server
      (never from POST data). Create the report inside `transaction.atomic()`
      and treat an `IntegrityError` from the open-report constraint as the
      duplicate case.
    - On success, add the success message "Thanks. Our moderators will review
      this listing." and redirect to `item:detail`.
  - `moderation/urls.py` (`app_name = "moderation"`):
    `path("item/<int:item_pk>/new/", views.report, name="report")`. Mount it in
    `django_project/urls.py` as `path("reports/", include("moderation.urls",
    namespace="moderation"))`, giving `/reports/item/<item_pk>/new/`. This
    matches `/reviews/item/<item_pk>/new/`.
  - `moderation/templates/moderation/report.html`: extend `core/base.html`. Use
    the same layout and tokens as `item/templates/item/form.html`: a heading
    "Report this listing", the item name, the reason through the `{% field %}`
    component (label, required marker, and `role="alert"` errors), a primary
    "Send report" button, and a secondary "Cancel" link back to the item.
  - `item/templates/item/detail.html`: add a small ghost "Report listing" link
    to `moderation:report` for any viewer who isn't the seller while the listing
    is visible. Anonymous viewers are sent to login by `@login_required`.
  - **Done when:**
    - A signed-in non-owner can submit a report and sees the thanks message.
    - An empty or over-1000-character reason re-renders the form with the error
      tied to the field and the typed text kept.
    - A second report while one is open is turned away with the duplicate
      message.
    - The seller gets a 404, and so does a removed item.
    - An anonymous visitor is redirected to `/login/?next=...`.

- [x] **5. Staff actions in Django admin.**
  - `moderation/services.py`. Each function takes the acting staff user, runs in
    `transaction.atomic()`, and returns the number of rows changed:
    - `remove_listings(items, staff_user)`: set `is_removed=True` and
      `removed_at=now` on listings that aren't already removed. Mark their open
      reports `actioned` with `resolved_by` and `resolved_at`.
    - `restore_listings(items, staff_user)`: set `is_removed=False` and
      `removed_at=None`. Reports are not reopened.
    - `dismiss_reports(reports, staff_user)`: set open reports to `dismissed`
      with `resolved_by` and `resolved_at`.
    - `suspend_users(users, staff_user)`: set `is_active=False`, skipping
      superusers and `staff_user`. Also return the skipped users so the admin
      can warn about them.
    - `reinstate_users(users, staff_user)`: set `is_active=True`.
    - After listing or user changes commit, call
      `item.views._bump_items_cache_version()` and delete
      `user_{seller_id}_all_items` for each affected seller.
  - `item/admin.py`: replace `admin.site.register(Item)` with an `ItemAdmin`:
    - `list_display` name, created_by, category, price, is_sold, is_removed,
      created_at.
    - `list_filter` is_removed and is_sold. `search_fields` name and
      created_by__username.
    - `readonly_fields` is_removed and removed_at, so moderation state changes
      only through the actions.
    - Actions "Remove selected listings" and "Restore selected listings". Each
      action requires the `change` permission, calls `log_change` per changed
      object, and reports the count with `message_user`.
  - `moderation/admin.py`:
    - `ListingReportAdmin`:
      - `list_display` item, reporter, status, created_at, resolved_by.
      - `list_filter` status. `search_fields` item__name and reporter__username.
        `list_select_related`.
      - Every field read-only, and `has_add_permission` returns False.
      - Actions "Remove reported listings", which runs `remove_listings` on the
        selected reports' items, and "Dismiss selected reports".
    - Unregister the default `User` admin and register a subclass of
      `django.contrib.auth.admin.UserAdmin`:
      - Actions "Suspend selected users" and "Reinstate selected users", with a
        warning that names any skipped users.
      - Override `save_model` to bump the items cache when `is_active` is in
        `form.changed_data`, so editing the checkbox directly behaves like the
        action.
  - **Done when:**
    - As a staff user at `/admin/`, removing a reported listing hides it from
      browse on the next request, marks its open reports actioned, and shows a
      LogEntry under the item's History. Restoring it brings it back.
    - Dismissing a report sets it to dismissed, and the reporter can then file a
      new report.
    - Suspending a seller hides their listings from browse right away. Their
      next request in another browser lands them logged out, and they can't log
      back in. Reinstating reverses all of this.
    - Trying to suspend yourself or a superuser leaves them active and shows the
      warning.

- [x] **6. End a suspended user's live chat.**
  - `conversation/consumers.py` `ChatConsumer.receive`: before `save_message`,
    re-check `await User.objects.filter(pk=self.user.pk,
    is_active=True).aexists()`. If it returns False, close the socket without
    saving or broadcasting. `connect` already rejects them, because after
    suspension the scope user resolves to anonymous.
  - **Done when:** after a user with an open chat tab is suspended, their next
    sent message isn't saved or delivered and the socket closes. The other
    member's socket is unaffected, and `manage.py check` passes.

## Files / areas

- `Puddle/item/models.py`, `Puddle/item/migrations/0002_*`,
  `Puddle/item/views.py`, `Puddle/item/admin.py`,
  `Puddle/item/templates/item/detail.html`
- `Puddle/moderation/` (new app: models, migrations, services, forms, views,
  urls, admin, `templates/moderation/report.html`, `tests.py` stub)
- `Puddle/django_project/settings/base.py` (`INSTALLED_APPS`),
  `Puddle/django_project/urls.py`
- `Puddle/core/views.py`
- `Puddle/favorite/views.py`
- `Puddle/cart/views.py`
- `Puddle/conversation/views.py`, `Puddle/conversation/consumers.py`
- `Puddle/orders/views.py`
- `Puddle/payment/views.py`
- `Puddle/dashboard/templates/dashboard/index.html`

## Data / contracts

**`Item` (item app), new fields:**

- `is_removed` - `BooleanField(default=False, db_index=True)`. Only moderation
  services change it.
- `removed_at` - `DateTimeField(null=True, blank=True)`. Set to
  `timezone.now()` on removal and cleared on restore.

**Visibility rule (single source):**
`ItemQuerySet.visible()` = `filter(is_removed=False, created_by__is_active=True)`.
`Item.is_visible` = `not self.is_removed and self.created_by.is_active`.
Visibility is separate from `is_sold`. Views that already filter `is_sold=False`
keep that filter and add `visible()`.

**`ListingReport` (moderation app):**

| Field | Type | Rule |
| --- | --- | --- |
| `item` | FK `item.Item`, `CASCADE`, related `reports` | set from the URL |
| `reporter` | FK `User`, `CASCADE`, related `listing_reports` | `request.user` only |
| `reason` | `TextField(max_length=1000)` | required, stripped |
| `status` | `CharField(max_length=10)`, choices `open` / `dismissed` / `actioned`, default `open`, indexed | changed only by services |
| `created_at` | `DateTimeField(auto_now_add=True)` | |
| `resolved_at` | `DateTimeField(null=True, blank=True)` | set on dismiss or action |
| `resolved_by` | FK `User`, `SET_NULL`, null, related `+` | the acting staff user |

- Constraint: `UniqueConstraint(fields=["item", "reporter"],
  condition=Q(status="open"), name="unique_open_report_per_user_item")`. This
  allows one open report per user per listing, plus re-reporting after a
  dismissal. Both SQLite and Postgres support it.
- Ordering: `-created_at`. `__str__`: `f"Report on {item} by {reporter}"`.
- Lifecycle: `open` changes to `dismissed` (staff dismissed it) or `actioned`
  (its listing was removed). It never returns to `open`. Restoring a listing
  doesn't touch its reports.

**Routes:** `GET|POST /reports/item/<item_pk>/new/` -> `moderation:report`
(login required). The view's results:

| Situation | Result |
| --- | --- |
| Valid submission | redirect to item detail with the success message |
| Duplicate open report | redirect to item detail with the info message |
| Seller, or item not visible | 404 |
| Invalid form | 200, form re-rendered with field errors |

There are no other new public routes. Staff actions live under `/admin/`.

**Authorization:**

- Reporter identity always comes from `request.user`.
- Admin actions rely on Django admin's `is_staff` gate plus the model's `change`
  permission.
- Detail-page bypass of the visibility rule is limited to
  `request.user == item.created_by` or `request.user.is_staff`.
- Suspension never applies to superusers or to the acting user.

**Rendering:** report reasons appear only in Django admin, which auto-escapes
them. No template uses `|safe` on them, and they are never shown to the public
or the seller.

**Caches:** removal, restore, suspend, and reinstate bump
`items_cache_version`, which clears browse and versioned related-items keys.
Removal and restore also delete `user_{seller_id}_all_items`.

## Testing

No test command is declared in `AGENTS.md`, so tests are not a gate (feature 15
adds the suite). No Verify command is declared either, so none was run while
writing this spec.

Verification for each step:

- `manage.py check` and `manage.py makemigrations --check --dry-run`, using the
  runtime confirmed in step 1.
- A manual walkthrough in the running app with two normal users and one staff
  user, covering each step's Done-when.

The review packet must say which of these actually ran. It must not claim
browser or WebSocket evidence that wasn't observed.

## Notes for the AI

- `Item.objects` becomes a custom manager. Existing `Item.objects.filter(...)`
  calls keep working unchanged.
- The webhook (`payment/webhooks.py`) loads items with `Item.objects.get` and
  must keep doing so. A paid order for a removed listing still marks it sold.
- `cart/cart.py` `__iter__` is unchanged. Removed items stay in the cart until
  the buyer removes them or checkout refuses them in step 3.
- `review/views.py` is unchanged. A paid buyer can still rate the seller of a
  removed listing.
- Import `_bump_items_cache_version` from `item.views` inside
  `moderation/services.py`. `item.views` must not import `moderation`, which
  keeps the import graph acyclic. `item/admin.py` imports
  `moderation.services`.
- Use `{% url %}` for every new link. New UI uses the Passage tokens already in
  `detail.html` and `form.html` (forest/coral, `btn`, `card`, `badge`), not the
  stale "teal" guidance in coding-standards.
- Keep comments sparse and explanatory, matching the existing views.

## Independent review

**Status:** passed
**Target commit:** 743e1ec1c91a39a8bf3c6f35dc6b67909d270fab
**Base commit:** 6091fa8cd8f701e6189ba20f881c220bec6c2949
**Base ref:** main
**Spec hash:** f06a32cc408fe25eddbb90a0c2a52085c9a6b7fe4b893f6aaa0fdaa3d390b7b5
**Prepared by:** claude
**Builder model:** claude-opus-5-5
**Requested reviewer:** claude
**Requested model:** claude-opus-5-5
**Requested execution:** automatic
**Requested at:** 2026-10-23T22:30:34Z
**Workflow:** regular
**Check required:** no
**Reviewer adapter:** claude
**Reviewer model:** claude-opus-5-5
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Reviewed at:** 2026-10-23T22:35:30Z
**Scope:** current
**Lenses:** quality, security, performance, tests
**Verdict:** passed
**Check result:** not-required

## Commands

- `git rev-parse HEAD` / `git merge-base main 743e1ec` / `shasum -a 256 blueprint/context/current-feature.md` / `git status --porcelain`: pass (HEAD, merge base, and spec hash match the request; only `blueprint/context/review.md` differs)
- `docker compose exec -T web sh -c "cd /code/Puddle && DJANGO_SETTINGS_MODULE=django_project.settings.local python manage.py check"`: pass (0 issues)
- `docker compose exec -T web sh -c "cd /code/Puddle && DJANGO_SETTINGS_MODULE=django_project.settings.local python manage.py makemigrations --check --dry-run"`: pass (no changes)
- `docker compose exec -T web sh -c "cd /code/Puddle && DJANGO_SETTINGS_MODULE=django_project.settings.local python manage.py showmigrations item moderation"`: pass (`item/0002` and `moderation/0001` applied on local SQLite)
- `manage.py shell` service probe inside a rolled-back transaction: pass (no rows or cache writes kept)
- Test command: unavailable (none declared in `AGENTS.md`)
- Lint / typecheck / Verify command: unavailable (none declared)

## Evidence

- Reviewed all 27 product files in the delta plus callers: `cart/cart.py`, `payment/services.py`, `payment/webhooks.py`, `review/views.py`, `dashboard/views.py`, `django_project/asgi.py`, the message and field components, and settings (default `ModelBackend`, so inactive users resolve to anonymous in HTTP and Channels).
- Probe confirmed: `visible()` matches `is_visible`; a duplicate open report raises `IntegrityError`; dismissing allows a re-report; `remove_listings` is idempotent (1 then 0), sets `removed_at`, and marks open reports `actioned` with `resolved_by`; restore clears `removed_at` and leaves reports resolved; `suspend_users` skips the acting user and superusers; a suspended seller's item fails `visible()` and `unavailable_items`; reinstate reverses it.
- Every Item lookup surface listed in the spec uses `visible()`. The webhook still uses `Item.objects.get`. `cart_remove` and `review:new` are unchanged, as the spec says. No `|safe` on any rendered value. Reporter and item come from the server. Admin actions declare `permissions=["change"]`.
- Cache invalidation is deferred with `transaction.on_commit` and bumps the browse version, which the related-items keys now include.

## Findings

- F-34 [P2] open: a suspended user's open chat socket keeps receiving messages
- F-35 [P3] open: checkout visibility guard queries each cart item's seller separately
- F-36 [P3] open: the `is_active` checkbox on the user change form bypasses the superuser and self guard
- F-37 [P3] open: a paid buyer can't reach or finish "Rate seller" for a removed listing

## Remaining risk

- No test command is declared, so services, the report view's branches, and the partial unique constraint have no automated coverage (deferred to feature 15).
- No lint, typecheck, or Verify command is declared, so none ran.
- Check was not required and wasn't run. No browser, admin UI, login, or WebSocket behavior was observed; those were reviewed from code only.
- `select_for_update` and the partial unique constraint were exercised on SQLite only, not Postgres.
