# Coding Standards

> Your conventions, adopted from the existing codebase (Django + Postgres +
> Channels + Celery + Stripe). Edit these as the project's real conventions
> evolve.

## Python / Django

- Django 5.1, Python 3.12
- One Django app per bounded concern (`core`, `item`, `cart`, `orders`,
  `payment`, `conversation`, `dashboard`) - a new feature area gets its own app
  rather than growing an existing one indefinitely
- Function-based views are the existing convention (no class-based views in the
  codebase today); match that unless a view genuinely needs CBV machinery
  (e.g. generic list/detail behavior)
- `@login_required` on any view that reads or writes a specific user's data
- Business rules that don't belong in a view or template go in the model
  (`Order.get_total_cost`, `Order.get_stripe_url`) or a small `forms.py`
  `clean_*`/`save` override - not duplicated across views
- Settings are split by environment: `django_project/settings/base.py` (shared
  defaults), `local.py` (SQLite, `DEBUG = True`), `prod.py` (Postgres, Redis,
  RabbitMQ, security flags). Add new settings to `base.py` unless they're
  genuinely environment-specific, then override in `local.py`/`prod.py`
- Secrets and environment-specific values go through `python-decouple`
  (`config("NAME")`), not hardcoded literals - `STRIPE_*` keys already follow
  this; `SECRET_KEY` currently does not and is a known gap (see
  `project-plan.md`)

## Project Structure

- `Puddle/<app>/` - one directory per Django app: `models.py`, `views.py`,
  `urls.py` (namespaced with `app_name`), `forms.py` where forms exist,
  `templates/<app>/*.html`, `migrations/`
- `Puddle/django_project/` - project-level config: `settings/`, root `urls.py`,
  `asgi.py` (Channels), `wsgi.py`, `celery.py`
- Cross-app model references use the `"app.Model"` string form
  (`OrderItem.product = ForeignKey("item.Item", ...)`) when it avoids a circular
  import; a direct import (`from item.models import Item`) is fine when there's
  no cycle, as `conversation/models.py` already does
- Real-time consumers live in `<app>/consumers.py` (see
  `conversation/consumers.py`), routed via Channels routing, separate from the
  synchronous `views.py`
- Background jobs live in `<app>/tasks.py` as `@shared_task` functions
  (`orders/tasks.py`), triggered from a view or signal, never called
  synchronously in the request path

## Naming

- Models: `PascalCase`, singular (`Item`, `Order`, `ConversationMessage`)
- Views, functions, variables: `snake_case`
- URL names: short and namespaced (`item:detail`, `cart:cart_add`), matched by
  `{% url %}` in templates - never hardcode a path
- Templates: `templates/<app>/<view>.html`, matching the view name where
  reasonable (`item/detail.html` for `item.views.detail`)

## Styling

- Tailwind CSS utility classes only, loaded via the CDN `<script>` in
  `core/templates/core/base.html` - there is no build step, no
  `tailwind.config.js`, and no compiled CSS pipeline
- All pages extend `core/base.html` and fill `{% block title %}` /
  `{% block content %}`
- Teal is the single accent color for primary actions/links; keep new UI
  consistent with the existing light-card-on-gray look rather than introducing
  a second palette

## Data Access

- Query through the Django ORM; no raw SQL in the current codebase
- Cache read-heavy, low-churn queries with Django's cache framework
  (`django.core.cache.cache`), as `item.views` and `dashboard.views` already do
  for listings and per-user item sets - key by the inputs that vary (query,
  category, user id) and explicitly `cache.delete(...)` the affected keys on
  writes (create/edit/delete) rather than trusting the timeout alone
- The cart is intentionally session-based, not a DB model - don't promote it to
  a model without a real reason (e.g. persisting carts across devices), since
  that would also change checkout and the context processor
  (`cart.context_processors.cart`)

## Validation & Error Handling

- Form-level validation via Django `forms.Form`/`ModelForm` (`NewItemForm`,
  `EditItemForm`, `SignupForm`, `LoginForm`); keep validation in the form, not
  scattered in the view
- Stripe webhook handling (`payment/webhooks.py`) is the model for
  external-callback code: verify the signature first, log and return the
  correct HTTP status for each failure mode (invalid payload, bad signature,
  missing order/item), and only mutate state once the event is confirmed valid
- `@csrf_exempt` is reserved for verified external webhooks (Stripe), never for
  a normal form view

## Testing

A Django `TestCase` suite covers the money path (`build-plan.md` item 15): cart
totals in `Puddle/cart/tests.py`, order creation from a cart in
`Puddle/orders/tests.py`, and the Stripe webhook's order/item state transitions
in `Puddle/payment/tests.py`. The other apps' `tests.py` files are still empty
stubs. The suite runs on `django_project.settings.test` with no external
services; run it with the Test command in `AGENTS.md`. Patch Celery `.delay`
calls and Stripe API calls in tests rather than relying on the network. Favor
logic with real inputs/outputs and edge cases over template rendering.

**The opt-in switch is one signal: a `test` command in the Commands section of
`AGENTS.md`.** Declare one and tests become a gate for logic-bearing steps.
Until then, verify logic changes by running the dev server and exercising the
flow, per Browser Verification below.

## Browser Verification

No browser test harness is configured (`Browser tests` is not declared in
`AGENTS.md`). For UI and integration behavior - browsing/searching items,
cart/checkout, real-time chat - verify manually against the running dev server
(`python manage.py runserver` or the Docker Compose stack) rather than assuming
the code works from reading it. Run `/browser-tests` if/when automated browser
coverage is wanted.

## Code Quality

- No commented-out code unless specified
- No unused imports or variables
- Keep functions under 50 lines when possible
- Match the existing logging convention in newer code (`payment/webhooks.py`
  uses `logging.getLogger(__name__)` with `.info`/`.error`/`.debug`) rather than
  `print()`

## Comments

Write code that explains itself; comment only what the code cannot say.
Over-commenting is a common AI tell, so resist it.

- Comment the **why**, not the **what**. Delete any comment that restates the code.
- No banner/header blocks, section dividers, or step-by-step narration of obvious
  code. A file does not need a comment announcing each region.
- A comment earns its place only when it captures something the code can't: a
  non-obvious decision, a gotcha or workaround, why a value is what it is, or a
  link to a spec or issue.
- Prefer self-documenting names and small functions over explanatory comments.
- Keep doc comments minimal: a one-line purpose on an exported function is
  plenty; don't write a docstring that just repeats the signature.
- When in doubt, leave the comment out.

## Writing

- No em dashes (U+2014) in generated content: docs, comments, commit messages,
  READMEs, specs. They read as AI-generated.
- Use a hyphen for `term - description` separators; rephrase prose with commas,
  parentheses, or a colon. Avoid en dashes and the ellipsis character too.
