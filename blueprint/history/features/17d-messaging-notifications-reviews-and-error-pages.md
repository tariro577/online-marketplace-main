# Feature: Messaging, notifications, reviews, and error pages

**From build-plan:** feature 17d

**Branch:** feature/messaging-notifications-reviews-and-error-pages

**Status:** verified

## Goal

Move the last product screens onto the Passage editorial-warm system that 17a
through 17c established: the inbox, the conversation (live chat) page, the new
conversation form, notifications, and the review form. Add branded 404 and 500
pages. Each page must be responsive from 375px with no horizontal scroll, usable
from the keyboard, AA contrast, and free of the old AliZon gray and teal
classes. This is mostly a presentation pass. The few behavior changes below are
listed explicitly and are all needed to make a stated page state work: a
non-member conversation returns 404 instead of crashing, the chat works over
HTTPS, and chat still sends without JavaScript.

## In scope

- **Inbox** (`conversation/inbox.html`): an `h1` "Inbox" on the shared heading
  scale (`font-display text-h2 md:text-h1`, as `favorite/list.html` uses). One
  row per conversation as a single link (`card card-hover`) to
  `conversation:detail`. Each row shows:
  - the item thumbnail (`alt=""`, because the item name is in the same link
    text),
  - the other member's username and the item name,
  - the latest message truncated to 80 characters, or "No messages yet",
  - the date in a `<time datetime>` element.

  Use an `.empty-state` with the copy "No conversations yet" and a Browse items
  action (`item:items`).
- **Conversation** (`conversation/detail.html`):
  - A header card with the item thumbnail, an `h1` naming the item, and
    "with <other member>". The item name links to `item:detail` unless
    `item.is_removed`, in which case show the name as plain text plus a
    `badge-neutral` "Listing removed". Show `badge-neutral` "Sold" when
    `item.is_sold`. Add a back link to the inbox.
  - A message list with `role="log"`, `aria-live="polite"`, and
    `aria-label="Messages"`. Own messages are right-aligned forest bubbles
    labelled "You". Other messages are left-aligned `paper-raised` bubbles with
    a `line` border and the sender's username. Each bubble shows its time in a
    `<time datetime>` element. With no messages, show "No messages yet. Say
    hello." inside the log.
  - A composer that is a real form: `method="post"` to `conversation:detail`
    with `{% csrf_token %}`, the `content` field rendered through
    `{% field %}` (label "Message"), and a `btn-primary` Send button. It works
    without JavaScript through the view's existing POST path.
  - A connection status line (`data-chat-status`, `aria-live="polite"`,
    `text-muted text-sm`) that JavaScript fills.
- **Chat script**: move the inline `<script>` into a new
  `Puddle/static_src/js/chat.js`, loaded with `defer` from
  `{% block extra_js %}`. The script reads the conversation id and the current
  username from `data-` attributes on the chat root. Template values are never
  interpolated into JavaScript. The script:
  - Opens `wss://` when `location.protocol` is `https:`, otherwise `ws://`, at
    `/ws/chat/<id>/`. Production sets `SECURE_SSL_REDIRECT`, so the hard-coded
    `ws://` is blocked as mixed content today.
  - On form submit, if the socket is `OPEN`, prevents the default, sends
    `{"message": <trimmed text>}`, clears the field, and keeps focus there.
    Otherwise it lets the form POST normally. It ignores blank input.
  - Submits on Enter, and inserts a newline on Shift+Enter. It ignores Enter
    while `event.isComposing`.
  - Builds incoming bubbles with `createElement` and `textContent` only, with
    the same classes as the server-rendered bubbles. It labels a bubble "You"
    when `created_by` equals the current username, and shows "Just now" as the
    time. Never use `innerHTML` (F-11).
  - Scrolls the log to the newest message on load and after each received
    message.
  - Sets the status to "Live" on open. On close or error, sets "Live updates are
    off. Messages still send; refresh to see new replies."
  - Removes every `console.log`.
- **New conversation** (`conversation/new.html`): add `item` to the view
  context. Show the heading "Message <seller username>" on the shared scale, an
  "About <item name>" line with the thumbnail, the existing form and error
  block, and a Cancel link (`btn-secondary`) back to `item:detail`.
- **Notifications** (`notification/list.html`):
  - An `h1` on the shared scale. "Mark all as read" becomes a `btn-secondary
    btn-sm`, shown only when `has_unread`.
  - One `card` per notification, keeping the existing text for each kind.
    Unread rows get a forest left border, a decorative `aria-hidden` dot, the
    existing sr-only "Unread: ", and `font-semibold` text.
  - Each row shows its time in a `<time datetime>` element and an Open
    `btn-ghost btn-sm`, keeping the existing POST form, with an sr-only suffix
    naming the notification kind ("Open message notification", "Open order
    notification", or "Open sale notification").
  - Use an `.empty-state` with "You're all caught up." and Browse items.
- **Review form** (`review/new.html`): align the heading to the shared scale,
  show the item thumbnail beside "For your purchase of "<item name>"", and add a
  Cancel link (`btn-secondary`) back to `item:detail`. The form fields, POST
  contract, and eligibility rules stay as they are.
- **404 page** (`Puddle/core/templates/404.html`): extends `core/base.html`.
  Title "Page not found". Copy: "This page doesn't exist or isn't available to
  you." Many permission checks deliberately raise `Http404`, so the copy must
  not claim the page is missing. Actions: Home (`core:index`, `btn-primary`) and
  Browse items (`item:items`, `btn-secondary`).
- **500 page** (`Puddle/core/templates/500.html`): a standalone HTML document
  that does **not** extend `base.html`. Django's default `server_error` renders
  it with no request and no context processors. It may use only
  `{% load static %}`, so no `{% url %}`, `request`, `user`, or database access.
  It links `css/fonts.css`, `css/app.css`, and the favicon, and shows the
  Passage mark and wordmark. Copy: "Something went wrong on our end." plus "Try
  again in a moment." Add a plain `href="/"` Home link.
- Rebuild `static_src/css/app.css` with `npm run build:css` after template
  changes and commit the compiled file.
- Add render tests for these views (see Testing).

## Out of scope

- Seed demo data, screenshots, and the README. Those are 17e.
- Unread indicators in the inbox, typing indicators, read receipts, message
  edit or delete, pagination, and sending timestamps over the socket.
- Changes to `ChatConsumer`, the routing, or the WebSocket payload shape
  (`message`, `created_by`).
- Where `new_conversation` redirects after a successful POST (`item:detail`
  today), the review eligibility rules, the notification `open` targets, and
  the URL shapes.
- 400 and 403 pages, a custom `handler404` or `handler500`, and Nginx error
  pages.
- Pages refreshed in 17a through 17c.
- Updating the stale Styling section of `coding-standards.md` (see Notes).

## Build loop

`workflow.stepReview` is `feature` and `checkpointCommits` is `disabled`.
Implement every step in order and keep the project working after each one, then
hand over one review packet at the end. Do not create checkpoint commits.
`/complete` creates the final feature commit.

## Build steps

- [x] **1. Error pages.** Add `core/templates/404.html` and
  `core/templates/500.html` as described in scope. Add the core tests.
  **Done when:** the core tests pass.
  - A GET of an unknown URL returns 404 with "Page not found" and the Home and
    Browse links.
  - A non-member's conversation URL returns the same page (proven in step 3).
  - `render_to_string("500.html")` with no context and no request succeeds,
    contains "Something went wrong on our end", and contains no `{% url %}`
    output or nav markup.
- [x] **2. Inbox.** In `conversation/views.py` `inbox`, add
  `.select_related("item").prefetch_related("members")` to the queryset. Keep the
  `latest_message` loop. Rebuild `inbox.html` as described in scope.
  **Done when:** the inbox tests pass.
  - The empty state renders for a user with no conversations.
  - A conversation row shows the other member's username, the item name, and the
    truncated latest message. It never shows the requesting user as the other
    member.
  - Another user's conversation never appears.
- [x] **3. Conversation page and chat script.** In `detail`, replace
  `.get(pk=pk)` with `get_object_or_404(Conversation.objects.filter(members=
  request.user), pk=pk)`. Pass `chat_messages =
  conversation.messages.select_related("created_by").order_by("created_at")`.
  Use the name `chat_messages`, not `messages`, so it doesn't shadow the Django
  messages context processor that `_messages.html` uses. Rebuild `detail.html`
  and add `static_src/js/chat.js` as described in scope.
  **Done when:** the detail tests pass.
  - A non-member and a missing id both get 404, not 500.
  - Messages render oldest first, with "You" on own messages and the username
    on others.
  - The form posts to the detail URL with a `content` field and a CSRF token.
  - The chat root carries the `data-` conversation id and username, and the page
    references `js/chat.js`.
  - A fallback POST creates a message authored by the requester and redirects
    back.
  - A message containing `<script>` renders escaped.
  - Manually, two browsers on the dev server under Daphne exchange messages live,
    the status line reads "Live", and Enter sends while Shift+Enter adds a
    newline. Report this as run or not run.
- [x] **4. New conversation and review form.** Add `item` to the
  `new_conversation` context. Rebuild `new.html` and align `review/new.html` as
  described in scope.
  **Done when:** the tests pass.
  - The new-conversation GET shows "Message <seller>" and the item name.
  - An empty POST shows the field error, with `role="alert"` from `{% field %}`.
  - Opening your own item redirects to the dashboard.
  - An eligible buyer's review GET shows the item name and the Cancel link.
  - A review POST with no rating shows the rating field error and creates no
    `Review`.
  - A non-buyer gets the 404 page.
- [x] **5. Notifications.** Rebuild `notification/list.html` as described in
  scope.
  **Done when:** the notification tests pass.
  - The empty state renders.
  - An unread notice shows "Unread:" and the Mark all as read button, and with
    only read notices the button is absent.
  - Each kind renders its text and its sr-only Open label.
  - Another user's notifications never appear.
- [x] **6. Final sweep.**
  - `grep` the 17d templates and `chat.js` for `gray-`, `teal-`, `red-`,
    `green-`, `bg-white`, `min-h-screen`, `innerHTML`, `console.log`, `|safe`,
    `badge-warning`, and `text-warning`, and expect no matches.
  - Run `npm run build:css` and confirm `app.css` changed only by adding or
    removing utilities.
  - Run the full Test command.
  - Manually check every 17d page at 375px and at desktop width on the dev
    server, using Tab to reach every action. Load `/missing/` with
    `DEBUG=False` to see the real 404.

  **Done when:** the grep is clean, the full suite passes (the 49-test baseline
  plus the new tests), and the manual checks are reported as run or explicitly
  not run.

## Files / areas

- `Puddle/conversation/templates/conversation/inbox.html`, `detail.html`,
  `new.html`
- `Puddle/conversation/views.py` (inbox queryset, `get_object_or_404` in detail,
  `chat_messages` and `item` context only)
- `Puddle/static_src/js/chat.js` (new; served from `STATICFILES_DIRS`, and
  `Puddle/static/` is untracked collectstatic output)
- `Puddle/notification/templates/notification/list.html`
- `Puddle/review/templates/review/new.html`
- `Puddle/core/templates/404.html`, `Puddle/core/templates/500.html` (new;
  `APP_DIRS` resolves them as `404.html` and `500.html`)
- `Puddle/static_src/css/app.css` (compiled from `Puddle/assets/css/input.css`)
- Tests: `Puddle/conversation/tests.py`, `Puddle/notification/tests.py`,
  `Puddle/review/tests.py`, and `Puddle/core/tests.py`. All four are empty stubs
  today.

## Data / contracts

- No model, migration, URL, form-field, or consumer changes.
- The WebSocket contract is unchanged:
  - Client to server: `{"message": string}`.
  - Server to client: `{"message": string, "created_by": username}`.
  - The path is `/ws/chat/<conversation id>/`.
  - The consumer still derives authorship from the authenticated connection and
    rejects non-members.
- The `conversation:detail` POST contract is unchanged: field `content`, and on
  success the view redirects to itself.
- Behavior changes, and only these:
  1. A conversation the requester isn't a member of, or that doesn't exist,
     returns 404 instead of raising `DoesNotExist` (a 500).
  2. Chat uses `wss://` on HTTPS pages.
  3. Without an open socket, Send performs the existing form POST.
- Chat root attributes: `data-conversation-id="{{ conversation.id }}"` and
  `data-username="{{ request.user.username }}"`, both autoescaped. The script
  reads them only through `dataset`.
- Times: `<time datetime="{{ value|date:'c' }}">` with visible `M j, Y g:i A`.
  Use `created_at` for messages, `modified_at` for inbox rows, and `updated_at`
  for notifications.
- The 500 template renders with an empty context and no request.

## Testing

The Test command is declared in `AGENTS.md`. The baseline run on main through
Docker was **49 tests, OK**. Add focused `TestCase` render tests using
`self.client` with `force_login`, following `dashboard/tests.py`:

- `core/tests.py`: the 404 page for an unknown URL, and `render_to_string` of
  `500.html` with no context.
- `conversation/tests.py`:
  - inbox: the empty state, the row content, and other-user isolation;
  - detail: 404 for a non-member and a missing id, oldest-first order with the
    "You" label, the form and `data-` attributes, the fallback POST, and an
    escaped `<script>` message;
  - new: GET content, the empty-POST error, and the own-item redirect.
- `review/tests.py`: an eligible GET, an invalid POST that creates no review,
  and 404 for a non-buyer. Build the paid order directly, as
  `dashboard/tests.py` does.
- `notification/tests.py`: the empty state, unread versus read, each kind's
  text, and isolation.

Django's test runner forces `DEBUG=False`, so `404.html` renders in tests.
Assert on visible text and key attributes. Don't snapshot whole HTML. No browser
test harness is declared, and `ChatConsumer` has no test seam in scope. The live
socket, keyboard, responsive, and visual checks in steps 3 and 6 are manual
against the dev server and must be reported as run or not run.

## Notes for the AI

- The Styling section of `blueprint/context/coding-standards.md` is still stale
  (CDN Tailwind, teal). Follow the repository: compiled Tailwind v4, the Passage
  tokens, and the component classes (`btn*`, `card`, `card-hover`, `badge*`,
  `empty-state`, `input`, `textarea`, and `avatar`). Flag it in the handoff.
- Keep template output autoescaped. Don't use `|safe` on message content,
  usernames, item names, or error strings. In `chat.js`, use `textContent`
  only.
- Don't use `badge-warning` or `text-warning` for text (3.4:1 fails AA). Check
  the timestamp color on forest bubbles. `text-paper/80` on `#1e3a32` must stay
  at least 4.5:1. Otherwise use solid `text-paper`.
- Live chat needs Daphne (`docker-compose up`). The plain `runserver` dev server
  serves the page, but the socket may not connect. The status line and the
  POST fallback cover that case, which is a good manual check of the error
  state.
- Observed, not fixed here: a message sent over the socket doesn't touch
  `Conversation.modified_at`, so inbox order and dates update only for POSTed
  messages. Raise it in the handoff as a `/fix` candidate.
- Copy patterns from refreshed pages: `favorite/list.html` for the heading and
  empty state, and `item/detail.html` for the `avatar` and seller card. Use
  `object-contain p-*` on `image_url` when `item.image` is empty.
- Run `npm run build:css` from the repository root before testing visually.

## Findings

### 17d/F-13 [P1] closed - Chat socket URL hardcodes `ws://`, so the newly required session cookie cannot reach it over the HTTPS stack

**File:** Puddle/conversation/templates/conversation/detail.html:49-51, config/nginx/default.conf.template:12-22, Puddle/django_project/settings/base.py:179
**Found:** 2026-09-08 by /audit (scope: current; lens: security, quality)
**Why it matters:** Three static facts line up. (1) `detail.html:50` builds the
socket URL as `` `ws://${window.location.host}/ws/chat/${roomName}/` `` with a
hardcoded plaintext scheme, ignoring `window.location.protocol`. (2) The
deployed topology is HTTPS: `config/nginx/default.conf.template` 301-redirects
port 80 to `https://` and serves the app from a `listen 443 ssl` block, and
`settings/prod.py:32` sets `SECURE_SSL_REDIRECT = True`. (3)
`settings/base.py:179` sets `SESSION_COOKIE_SECURE = True` for every
environment, so the session cookie is withheld from a non-TLS request outside
the browser's localhost exemption. A page served over `https://` therefore
opens a `ws://` socket, which browsers block as active mixed content, and even
a client that ignored that rule would connect without a session cookie. That
second path is what makes this a review finding for this delta rather than a
pure pre-existing bug: before `c9e9344`, a cookieless connection was accepted
anyway and live chat appeared to work (insecurely, which was exactly F-10);
after it, `connect()` correctly closes such a connection, so the deployment
defect stops being masked and surfaces as chat silently never delivering live
messages. Local development is unaffected, because `runserver` on
`http://127.0.0.1:8000` is same-scheme and browsers treat localhost as a
trustworthy origin for Secure cookies.
**Unverified because:** no runtime evidence was produced. There is no test
runner, no browser harness, and no `Verify` command in the project; Check was
not required for this request; and this review could not exercise the stack,
since Django is not importable from the ambient Python and no virtualenv
exists. The compose HTTPS listener also cannot be started from a clean clone
(`Puddle/ssl/alizon.key` is referenced by the nginx template but is not a
tracked file, only `alizon.crt` is), so whether anyone has actually reached the
chat page over TLS is unconfirmed. The code, nginx, and settings facts above
are each confirmed by reading.
**Suggested fix:** Derive the scheme from the page:
`const wsScheme = window.location.protocol === "https:" ? "wss:" : "ws:";` and
build the URL from it. One line, no behavior change on local HTTP, and it lets
the new membership check be exercised over TLS. Worth confirming during the
`/release` or build-plan item 16 deployment pass, together with the missing
`alizon.key`.
**Resolution:** Fixed in feature 17d (`feature/messaging-notifications-reviews-and-error-pages`). The inline script moved to `Puddle/static_src/js/chat.js`, which opens `wss://` when `location.protocol` is `https:` and `ws://` otherwise. Static fix only: no TLS stack was exercised, so `/audit` should confirm before closing.
Closed 2026-10-26 by /audit (scope: current; all lenses). Re-examined `Puddle/static_src/js/chat.js:69-74`: the scheme is `wss` whenever `window.location.protocol === "https:"`, the old inline `ws://` script is gone from `detail.html`, and the URL is built only from `location.host` plus the `encodeURIComponent`-encoded `dataset.conversationId`. `config/nginx/default.conf.template` proxies `/ws/` to Daphne with the Upgrade headers inside the `listen 443 ssl` block, so a `wss://` request carries the Secure session cookie to `ChatConsumer`'s membership check. No new defect introduced. TLS was still not exercised at runtime (the untracked `alizon.key` remains a deployment item for `/release`).

## Independent review

**Status:** passed
**Target commit:** fa6fe6e5392bfc0e9f6932ebdecea8bd97f7acd9
**Base commit:** 5d8d7a4cd3d0d9a7fc1264a8769d80940fd8572e
**Base ref:** main
**Spec hash:** 14613f498ff101581b8726a0916741ebbf00f14882e3e111b24b9b64ebb18259
**Prepared by:** claude
**Builder model:** claude-opus-5-5
**Requested reviewer:** claude
**Requested model:** claude-opus-5-5
**Requested execution:** automatic
**Requested at:** 2026-10-26T06:18:23Z
**Workflow:** regular
**Check required:** no
**Reviewer adapter:** claude
**Reviewer model:** claude-opus-5-5
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Reviewed at:** 2026-10-26T06:22:45Z
**Scope:** current
**Lenses:** quality, security, performance, tests
**Verdict:** passed
**Check result:** not-required

## Commands

- `git rev-parse HEAD`, `git merge-base main HEAD`, `shasum -a 256 blueprint/context/current-feature.md`, `git status --short`: pass (target, merge base, and spec hash match; only `review.md` modified)
- `git diff 5d8d7a4..fa6fe6e` (all 17 changed paths, excluding review.md and findings.md from code scope): reviewed
- `docker-compose run --rm --no-deps -e DJANGO_SETTINGS_MODULE=django_project.settings.test -w /code/Puddle web python manage.py test`: pass (74 tests, OK)
- Spec step 6 forbidden-class sweep (`gray-`, `teal-`, `red-`, `green-`, `bg-white`, `min-h-screen`, `innerHTML`, `console.log`, `|safe`, `badge-warning`, `text-warning`) over the 17d templates and `chat.js`: pass (no matches)
- `grep -F` of compiled `static_src/css/app.css` for the new arbitrary and variant utilities (`max-h-[60vh]`, `max-w-[85%]`, `text-[1.7rem]`, `[&_textarea]`, `text-paper/80`, `border-l-forest`): pass (all present)

## Evidence

- `conversation/views.py:78-80`: `detail` now uses `get_object_or_404(Conversation.objects.filter(members=request.user), pk=pk)` before the method branch, so non-member GET and POST both 404; `DetailTests.test_non_member_gets_404` and `test_missing_conversation_gets_404` pass.
- `chat.js`: socket scheme follows `location.protocol` (wss on https), conversation id is read via `dataset` and `encodeURIComponent`-encoded, incoming bubbles use `createElement`/`textContent` only, payloads are type-checked after a guarded `JSON.parse`, blank input is ignored, and a non-open socket falls through to the form POST. No template value is interpolated into JS; `data-username` and `data-conversation-id` are autoescaped.
- Message notifications fire from a `post_save` signal on `ConversationMessage` (`notification/signals.py:14`), so the new fallback POST and the socket path both notify.
- `500.html` uses only `{% load static %}` and `href="/"`; `core/tests.py` renders it via `render_to_string` with no context or request. `404.html` extends `base.html` and renders through Django's `page_not_found` with a request (test passes under test-runner `DEBUG=False`).
- Contrast: `text-paper/80` over forest `#1e3a32` composites to about 7.6:1 (spec floor 4.5:1).
- Queries: inbox adds `select_related("item")` and `prefetch_related("members")`; detail uses `select_related("created_by")` for `chat_messages`; notification list already selects `actor`, `conversation__item`, `order`.
- Re-examined F-13 (closed, agree), F-14, F-40, F-41 (still open P3, notes added).

## Findings

- None new. No P0 or P1 finding is `open` or `fixed` in the ledger.
- Re-examined and left open: F-14 [P3], F-40 [P3], F-41 [P3].

## Remaining risk

- Freshness: after the step 1 checks passed, an edit not made by the reviewer added a duplicate `**Status:** verified` line near the top of the working-tree `blueprint/context/current-feature.md` (hash now `538edc4717bbec81d98d6d8449d049693da426e7093a61ba928b6126b9f3cfec`). This receipt covers the target spec hash recorded above. It stays stale until that edit is reverted, or until a new checkpoint is prepared and reviewed.
- No lint or formatter is configured, so no lint signal was available.
- No browser test harness is declared: live two-browser WebSocket chat under Daphne, Enter/Shift+Enter behavior, IME composition, 375px responsive layout, and keyboard Tab order were not exercised in this review.
- `chat.js` has no automated test (no JS test runner), and `ChatConsumer` has no test seam; the socket path was verified by reading only.
- No TLS/`wss://` run was performed; the untracked `alizon.key` still blocks the Compose HTTPS listener (deployment item for `/release`).
- No test posts to `conversation:detail` as a non-member; the guard runs before the POST branch, so GET coverage exercises the same line, but the write path is not asserted directly.
- `form.requestSubmit()` is unavailable in Safari before 16; on those browsers Enter would do nothing (button click still works). Not verified on a real browser.
- Inbox still runs one latest-message query per conversation and inbox, chat log, and notifications remain unpaginated, as the spec accepts.
