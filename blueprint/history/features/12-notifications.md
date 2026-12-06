# Feature: Notifications

**From build-plan:** feature 12

**Branch:** `feature/notifications`

**Status:** verified (all steps and checks passed, awaiting `/complete`)

## Goal

Signed-in users get an in-app notice when someone sends them a chat message or
when an order they bought or sold from is paid. A "Notifications" nav link
shows an unread count on every page. A notifications page lists the notices,
opens the related page, and marks notices read.

Decisions confirmed with the user before writing this spec:

- In-app only. No email in this feature.
- The unread count is computed when a page loads. No WebSocket push.
- One unread notice per conversation per recipient. New messages update it
  instead of adding more.
- When an order is paid, the buyer and each seller with items in it are
  notified.

## In scope

- New `notification` Django app with a `Notification` model and migration.
- Message notices for every path that creates a `ConversationMessage`:
  `conversation.views.new_conversation`, the `conversation.views.detail` POST,
  and `ChatConsumer.save_message` (WebSocket).
- Order-paid notices created by the Stripe webhook only when an order moves
  from unpaid to paid.
- A `/notifications/` page that lists the user's notices, with "Open"
  (mark read, then redirect to the related page) and "Mark all as read".
- Opening a conversation marks that conversation's message notice read.
- An unread count in the nav for authenticated users, supplied by a context
  processor.
- Django admin registration for `Notification`, to help inspect data.

## Out of scope

- Email or any other non-in-app channel.
- Live badge updates over WebSocket, browser push, or sound.
- Per-message unread state in the inbox or chat UI.
- Any order status besides paid. No refunds, shipping, or cancellation exist
  today.
- Notification preferences or muting.
- Pagination or retention limits. The list is unbounded, like
  `orders:history` and the inbox.
- Fixing `conversation.views.detail` returning a 500 instead of a 404 for
  non-members (it uses `.get()` without handling). This is a pre-existing
  issue. Raise it with `/fix` separately.
- Changes to how the webhook handles missing orders or items, beyond the
  notification hook.

## Build loop

`workflow.stepReview` is `feature` and `workflow.checkpointCommits` is
`disabled`. Build all steps below in order without stopping for approval
between them. Run each step's check before moving on. Then present one review
packet covering the whole feature. Do not create checkpoint commits.
`/complete` creates the final feature commit.

The Stripe webhook is payment code, so `qualityGates.regular.independentReview:
when-sensitive` is expected to select an independent review before
`/complete`.

## Build steps

- [x] **1. App and model.** Create `Puddle/notification/` (`apps.py`,
  `models.py`, `admin.py`, `migrations/`, empty `tests.py` stub matching other
  apps). Add `"notification.apps.NotificationConfig"` to `INSTALLED_APPS` in
  `settings/base.py`. Define `Notification` exactly as in Data / contracts.
  Register it in admin with `list_display` (recipient, kind, is_read,
  updated_at). Generate the migration with `makemigrations notification`.
  **Done when** `migrate` applies cleanly on SQLite,
  `makemigrations --check --dry-run` reports no changes, and in
  `manage.py shell`, creating a second unread `message` notice for the same
  recipient and conversation raises `IntegrityError`. A duplicate
  (recipient, order, kind) must also raise `IntegrityError`.

- [x] **2. Message notices.** Add `notification/services.py` with
  `notify_new_message(message)` and `mark_conversation_read(user,
  conversation)` per Data / contracts. Add `notification/signals.py` with a
  `post_save` receiver on `conversation.ConversationMessage` that calls
  `notify_new_message` only when `created` is true. Connect it in
  `NotificationConfig.ready()`. The receiver logs and swallows exceptions
  (`logger.exception`) so a notification failure never blocks a chat message.
  **Done when** on the dev server, these three paths each leave exactly one
  unread `message` notice for the other member and none for the sender:
  starting a conversation from an item page, posting via the conversation
  form, and sending over the WebSocket (if Redis/Daphne is available, otherwise
  record it as not run). Sending three more messages leaves the notice count
  at 1, with `updated_at` advanced. Confirm with `manage.py shell` queries.

- [x] **3. Order-paid notices.** In `payment/webhooks.py`, read
  `was_paid = order.paid` before it is mutated. After the existing
  item-marking loop finishes, call `notify_order_paid(order)` only when
  `was_paid` is false. Wrap the call so an exception is logged with
  `logger.exception` and the webhook still returns 200, because payment state
  is already committed and is the source of truth. Add `notify_order_paid` to
  `services.py`. **Done when** in `manage.py shell`, calling
  `notify_order_paid` on an order with items from two sellers creates one
  `order_paid` notice for the buyer and one `item_sold` notice per seller.
  Calling it a second time creates nothing new. Code reading confirms the
  webhook only calls it on the unpaid to paid transition. If Stripe CLI is
  available, replay a `checkout.session.completed` event twice and record the
  result. Otherwise record live webhook evidence as not run.

- [x] **4. Notifications page.** Add `notification/views.py` (`notification_list`,
  `open_notification`, `mark_all_read`), `notification/urls.py`
  (`app_name = "notification"`), and
  `templates/notification/list.html`. Include them in `django_project/urls.py`
  at `notifications/` with `namespace="notification"`, before the `core`
  catch-all. **Done when** on the dev server, `/notifications/` shows the
  user's notices newest-updated first, with unread rows visibly distinct.
  "Open" marks the notice read and lands on the right page. "Mark all as read"
  clears unread state. Posting to another user's `/notifications/<id>/open/`
  returns 404. A GET to either POST URL returns 405. Logged-out access
  redirects to `/login/`. A user with no notices sees the empty state.

- [x] **5. Nav badge and read-on-view.** Add
  `notification/context_processors.py` with `notifications(request)`, register
  it in `TEMPLATES` in `settings/base.py`, and add a "Notifications" link with
  an unread badge to the authenticated nav in `core/templates/core/base.html`.
  In `conversation.views.detail`, call `mark_conversation_read(request.user,
  conversation)` on GET, after the membership-scoped lookup. **Done when** the
  badge shows the correct count on any page for a user with unread notices.
  The badge is absent at zero, and absent with no extra query for anonymous
  users. Opening a conversation from the inbox removes its notice from the
  count on the next page load.

## Files / areas

- New: `Puddle/notification/__init__.py`, `apps.py`, `models.py`, `admin.py`,
  `services.py`, `signals.py`, `context_processors.py`, `views.py`, `urls.py`,
  `tests.py` (stub), `migrations/0001_initial.py`,
  `templates/notification/list.html`
- `Puddle/django_project/settings/base.py`: `INSTALLED_APPS`, `TEMPLATES`
  context processors
- `Puddle/django_project/urls.py`: `notifications/` include
- `Puddle/payment/webhooks.py`: transition-guarded `notify_order_paid` call
- `Puddle/conversation/views.py`: `mark_conversation_read` in `detail` on GET
- `Puddle/core/templates/core/base.html`: nav link and badge

No change to `conversation/consumers.py`. Its `acreate` runs the model's sync
`save()`, so the `post_save` signal fires for WebSocket messages too.

## Data / contracts

### `Notification` model (`notification/models.py`)

| Field | Type | Notes |
| --- | --- | --- |
| `recipient` | FK `User`, `CASCADE`, `related_name="notifications"` | Owner. Every query is scoped by it. |
| `kind` | `CharField(max_length=20, choices=Kind.choices)` | `Kind` is a `TextChoices`: `MESSAGE = "message"`, `ORDER_PAID = "order_paid"`, `ITEM_SOLD = "item_sold"` |
| `actor` | FK `User`, `null=True`, `blank=True`, `SET_NULL`, `related_name="+"` | Latest sender for `message`. `NULL` for order kinds. |
| `conversation` | FK `"conversation.Conversation"`, `null=True`, `blank=True`, `CASCADE`, `related_name="notifications"` | Set only for `message` |
| `order` | FK `"orders.Order"`, `null=True`, `blank=True`, `CASCADE`, `related_name="notifications"` | Set only for `order_paid` and `item_sold` |
| `is_read` | `BooleanField(default=False)` | |
| `created_at` | `DateTimeField(auto_now_add=True)` | |
| `updated_at` | `DateTimeField(auto_now=True)` | Bumped when a grouped message notice is updated |

`Meta`:

- `ordering = ("-updated_at",)`
- `indexes = [models.Index(fields=["recipient", "is_read"])]`
- `constraints`:
  - `UniqueConstraint(fields=["recipient", "conversation"],
    condition=Q(kind="message", is_read=False),
    name="unique_unread_message_notification")`
  - `UniqueConstraint(fields=["recipient", "order", "kind"],
    condition=Q(order__isnull=False), name="unique_order_notification")`

Message content is never copied into a notification. Text is built from the
related objects at render time.

### Services (`notification/services.py`)

- `notify_new_message(message)`: recipients are
  `message.conversation.members` excluding `message.created_by_id`. For each
  recipient: run `Notification.objects.filter(recipient=r, kind=MESSAGE,
  conversation=c, is_read=False).update(actor=message.created_by,
  updated_at=timezone.now())`. If it updated 0 rows, `create(...)` inside
  `transaction.atomic()`. On `IntegrityError` (a concurrent create won), run
  the update again. `.update()` bypasses `auto_now`, so `updated_at` is set
  explicitly.
- `notify_order_paid(order)`: if `order.user_id` is set,
  `get_or_create(recipient_id=order.user_id, kind=ORDER_PAID, order=order)`.
  For each distinct `product.created_by_id` across `order.items`, excluding
  the buyer, `get_or_create(recipient_id=seller_id, kind=ITEM_SOLD,
  order=order)`. Wrap each `get_or_create` call so an `IntegrityError` from a
  concurrent redelivery counts as "already exists".
- `mark_conversation_read(user, conversation)`:
  `Notification.objects.filter(recipient=user, kind=MESSAGE,
  conversation=conversation, is_read=False).update(is_read=True)`.

### Routes (`notification/urls.py`, mounted at `/notifications/`)

| URL | Name | Method | Behavior |
| --- | --- | --- | --- |
| `/notifications/` | `notification:list` | GET | `@login_required`. `request.user.notifications.select_related("actor", "conversation__item", "order")` |
| `/notifications/<int:pk>/open/` | `notification:open` | POST (`@require_POST`) | `@login_required`. `get_object_or_404(Notification, pk=pk, recipient=request.user)`, so another user's id returns 404. Set `is_read=True`, then redirect to the target. |
| `/notifications/read-all/` | `notification:mark_all_read` | POST (`@require_POST`) | `@login_required`. Mark all of the user's unread notices read, then redirect to `notification:list`. |

Open targets are computed on the server from `kind`. No URL is stored or
accepted from the client.

- `message` goes to `conversation:detail` with `pk=conversation_id`
- `order_paid` goes to `orders:history`
- `item_sold` goes to `dashboard:sold_items`

### Context processor

`notification.context_processors.notifications(request)` returns
`{"unread_notification_count": n}`. `n` is
`request.user.notifications.filter(is_read=False).count()` for authenticated
users. For anonymous users it returns 0 without querying.

### Rendering (`list.html`, nav)

- The page extends `core/base.html` and uses the existing light-card-on-gray
  look with a teal accent (match `favorite/list.html`).
- Row text, with all values auto-escaped (no `|safe`):
  - `message`: "{{ actor.username }} sent you a message about
    {{ conversation.item.name }}". Use "Someone" when `actor` is null.
  - `order_paid`: "Your order #{{ order.id }} has been paid."
  - `item_sold`: "Order #{{ order.id }} for your item has been paid."
- Each row shows `updated_at|date:"M j, Y h:i A"`. An unread row gets a teal
  left border, bold text, and visually hidden "Unread" text so the state is not
  shown by color alone.
- "Open" is a CSRF-protected POST form button styled as a link.
  "Mark all as read" is a POST form, shown only when an unread row exists.
- Empty state: "You're all caught up." plus a teal "Browse items" link to
  `item:items`.
- Nav: a "Notifications" link to `notification:list`. When the count is above
  0, show a teal badge with the count. The link's `aria-label` reads
  "Notifications, N unread", or just "Notifications" at zero.

## Testing

No test command or Browser tests command is declared in `AGENTS.md`, and no
Verify command exists. Logic tests are not a gate (`logicTests:
when-configured`). Leave `notification/tests.py` as the standard empty stub;
feature 15 owns test coverage.

For each step, verify with:

- `cd Puddle && DJANGO_SETTINGS_MODULE=django_project.settings.local python manage.py check`
- `... python manage.py makemigrations --check --dry-run`
- `manage.py shell` queries for the data rules (constraints, grouping,
  idempotency)
- The dev server for page behavior. It needs the `.env` Stripe/secret values
  and a local Redis for the cache. WebSocket chat also needs Daphne and a
  channel layer.

Record any check that could not be run (for example a live Stripe webhook
replay or WebSocket send) as not run. Do not claim it passed.

## Notes for the AI

- `Item.is_sold` and `Order.paid` stay webhook-owned. This feature only reads
  `order.paid` to detect the transition and never writes either field.
- The guard is the `was_paid` snapshot. The unique constraint is the backstop
  for concurrent Stripe redeliveries. Keep both.
- Keep the existing webhook flow and its log lines. Add the snapshot and one
  guarded call. Do not restructure the handler.
- A recipient who has the conversation open live will still get an unread
  notice for messages that arrive over the WebSocket. It clears the next time
  they load that conversation. This is the accepted trade-off for page-load
  delivery.
- Match existing conventions: function-based views,
  `logging.getLogger(__name__)`, namespaced URL names in templates, Tailwind
  utilities only, and no em dashes in code comments.
- Use string FK references (`"conversation.Conversation"`, `"orders.Order"`)
  in `notification/models.py`. Import the `conversation` model inside
  `signals.py` and the services from `payment/webhooks.py` to avoid import
  cycles.

## Verification evidence

Run with a scratch virtualenv outside the repo (requirements minus `uwsgi`,
which does not build on this machine) against a scratch copy of
`Puddle/db.sqlite3`, using locmem cache and the in-memory channel layer. The
user's own `db.sqlite3` was not migrated or modified. Docker was not running.

- `manage.py check`: pass, no issues. `makemigrations --check --dry-run`: no
  changes. `migrate`: `notification.0001_initial` applied cleanly.
- Step 1: duplicate unread `message` notice and duplicate (recipient, order,
  kind) both raise `IntegrityError`; a new unread notice is allowed once the
  old one is read.
- Step 2 (Django test client and Channels `WebsocketCommunicator`, not a live
  dev server or Redis/Daphne): `new_conversation`, `detail` POST, and
  WebSocket send each leave exactly one unread notice for the other member
  and none for the sender. Three more messages keep the count at 1 with
  `updated_at` advanced and `actor` set. A raising notifier is logged and the
  message is still saved.
- Step 3: `notify_order_paid` on a two-seller order creates `order_paid` for
  the buyer and one `item_sold` per seller; a second call creates nothing. A
  guest order notifies sellers only. Simulated `checkout.session.completed`
  posted twice (signature check mocked) returns 200 both times with 3 notices
  total. A raising notifier is logged, the webhook returns 200, and the order
  stays paid. Live Stripe CLI replay: not run (Stripe CLI not installed).
- Step 4 (test client): logged-out redirects to `/login/`; newest-updated
  ordering; unread marker and "Mark all as read" shown only with unread rows;
  GET to open and read-all returns 405; another user's open returns 404 and
  leaves it unread; open redirects to `/inbox/<id>/`, `/orders/history/`,
  `/dashboard/sold/` and marks read; read-all clears only the user's notices;
  empty state renders; item names are escaped.
- Step 5 (test client): badge and `aria-label` "Notifications, 1 unread" on
  five pages; absent at zero; the context processor runs 0 queries for an
  anonymous user; GET of the conversation clears its notice on the next page
  load; an invalid POST to the conversation does not mark it read.
- Visual review in a real browser on the dev server: not run.

## Independent review

**Status:** passed
**Target commit:** fa341bacf55fc1936636c6393be94df4cc541641
**Base commit:** 85bb176b338cf00598592c2a7462406f1203c387
**Base ref:** origin/main
**Spec hash:** 49eb3107b9582fc601d652e995bbc8725814b84d9dba19e5623955de276a54d4
**Prepared by:** claude
**Builder model:** claude-opus-5-5
**Requested reviewer:** claude
**Requested model:** claude-opus-5-5
**Requested execution:** automatic
**Requested at:** 2026-10-23T18:05:19Z
**Workflow:** regular
**Check required:** no

**Reviewer adapter:** claude
**Reviewer model:** claude-opus-5-5
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Reviewed at:** 2026-10-23T18:08:07Z
**Scope:** current
**Lenses:** quality, security, performance, tests
**Verdict:** passed
**Check result:** not-required

### Commands

- `git rev-parse HEAD`, `git merge-base origin/main HEAD`, `shasum -a 256 blueprint/context/current-feature.md`, `git status --porcelain=v1 --untracked-files=all`: pass (HEAD, merge base, and spec hash match the request; only `blueprint/context/review.md` differed from the target)
- `git diff 85bb176..fa341ba -- Puddle/`: pass (19 files: new `notification` app, webhook hook, conversation read-on-view, nav badge, settings, URLs, spec)
- `manage.py check` (scratch venv, scratch SQLite copy, locmem cache, in-memory channel layer): pass, no issues
- `manage.py makemigrations --check --dry-run` (scratch): pass, no changes detected
- `manage.py migrate` (scratch): pass, `notification.0001_initial` already applied, nothing pending
- `manage.py shell` probe (scratch DB, all writes rolled back; Stripe signature check mocked): pass as a probe, reproduced F-16 and F-17
- Project `Verify`, lint, typecheck, test, browser-test, security, and performance commands: unavailable (none declared in `AGENTS.md`)

### Evidence

- Authorization: `notification/views.py:24` scopes `open_notification` by `recipient=request.user` (another user's id is a 404); `notification_list` and `mark_all_read` query only `request.user.notifications`; all three are `@login_required`; both mutating views are `@require_POST` and the template forms carry `{% csrf_token %}`.
- Redirect targets in `open_notification` (`views.py:29-33`) are derived from `kind` on the server; no URL is stored or accepted from the client, so there is no open redirect.
- Rendering: `list.html` uses only auto-escaped variables (no `|safe`); message content is never copied into a notification.
- Webhook (`payment/webhooks.py:42-87`): the only changes are the `was_paid` snapshot and one guarded, exception-logged `notify_order_paid` call after the item loop; signature verification, status codes, and existing log lines are unchanged; `Order.paid`/`Item.is_sold` are not written by the notification code.
- Concurrency: `notify_new_message` (update, then create in a savepoint, then re-update on `IntegrityError`) and `_get_or_create_order_notice` (savepoint plus `unique_order_notification`) are idempotent under concurrent redelivery; the signal receiver wraps the work in a savepoint and swallows/logs failures so a chat message is never blocked.
- Guest orders: `order.items.exclude(product__created_by_id=None)` compiles to `isnull`, so a guest order notifies every seller and no buyer, matching the spec.
- Queries: the list view uses `select_related("actor", "conversation__item", "order")` and evaluates the queryset once (the `any()` and the template share its cache); the context processor issues one indexed `(recipient, is_read)` count for authenticated users and none for anonymous users.
- `open_notification` saves with `update_fields=["is_read"]`, so `auto_now` does not bump `updated_at` and list ordering is stable.
- F-16 probe: delivery 1 with `cache.delete` raising returned 500 with `order.paid=True` and 0 notices; the redelivery returned 200 and still 0 notices.
- F-17 probe: 10 message-then-read cycles left 10 message notification rows for one recipient and one conversation.

### Findings

- F-16 [P2] open: a webhook delivery that fails after `order.paid` is committed permanently drops the order notices, because the retry sees `was_paid=True` (`payment/webhooks.py:43-87`).
- F-17 [P3] open: message notices add one row per read cycle, so the unbounded notifications list grows with chat turns (`notification/services.py:11-34`).
- No P0 or P1 finding is open or fixed. Existing ledger entries F-01 to F-15 are outside this delta and were not re-examined or changed.

### Remaining risk

- No `Verify`, lint, typecheck, or test command is declared in `AGENTS.md`; `notification/tests.py` is an empty stub (spec defers coverage to build-plan feature 15), so no automated regression protects the grouping, idempotency, or authorization rules.
- No `Browser tests` command is declared; the notifications page, nav badge, and `aria-label` were not visually reviewed in a real browser.
- Live Stripe webhook replay not run (no Stripe CLI or test-mode session); webhook behavior was exercised only with the signature check mocked.
- Live WebSocket chat over Daphne and Redis not exercised by this review; the signal path for `ChatConsumer.save_message` was confirmed by reading (`acreate` runs the sync `save()`).
- Postgres-specific behavior (partial unique indexes and the `IntegrityError` retry under concurrent transactions) was reasoned about but not run; only SQLite was available.
- Check was not required and was not run.
