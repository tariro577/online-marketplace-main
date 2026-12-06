# Feature: Favorites / saved items

**From build-plan:** feature 10

**Status:** verified (all steps and checks passed, awaiting `/complete`)

## Goal

Buyers can save an item to a personal list and view that list, so they can
return to items they are interested in without searching for them again.

## In scope

- A `Favorite` model joining `User` and `Item`, with a per-user unique
  constraint so the same item cannot be saved twice
- A POST toggle route: save an unsaved item, unsave a saved one
- A "Save item" / "Remove from favorites" button on the item detail page
  (buyer side only)
- A personal saved-items page at `/favorites/` listing the user's saved items
  as cards (image, name, price, link to detail) with a remove action per card
- A "Favorites" nav link for authenticated users, matching the existing nav
  links

## Out of scope

- Sharing, exporting, or any list view beyond the owner's own
- Public favorite counts on browse cards or anywhere else
- Re-deriving or displaying sold state on the saved list; `Item.is_sold`
  stays owned by the existing flows (see the overview's data-model lock)
- Notifications, email, or any Stripe, Celery, or Channels integration
- Django admin registration; favorites are managed through the UI only
- Any change to cart, checkout, or the browse-listing cache

## Build loop

Per `blueprint/config.json`: `workflow.stepReview` is `feature`, so present
one review packet after all steps rather than after each step.
`workflow.checkpointCommits` is disabled, so no per-step commit prompts.
`/complete` creates the final feature commit.

Work on branch `feature/favorites-saved-items`.

## Build steps

1. [x] Create the `favorite` app and the `Favorite` model.
   - `python manage.py startapp favorite` inside `Puddle/`; add
     `favorite.apps.FavoriteConfig` to `INSTALLED_APPS` in
     `django_project/settings/base.py`, next to `review.apps.ReviewConfig`.
   - Model per the Data / contracts section. Import `Item` directly with
     `from item.models import Item` (no cycle, same as
     `conversation/models.py`); generate the migration.
   - Done when: `cd Puddle && DJANGO_SETTINGS_MODULE=django_project.settings.local
     python manage.py makemigrations favorite && python manage.py migrate`
     succeeds, `python manage.py check` is clean, and a second insert for the
     same `(user, item)` pair is rejected by the unique constraint
     (observable as `IntegrityError` in `manage.py shell`).

2. [x] Add the toggle view and routes.
   - `favorite/views.py`: function-based `@login_required` + `@require_POST`
     `toggle(request, item_pk)`; load the item with `get_object_or_404`;
     reject the item's owner with `Http404` (mirrors `review.views.new`); if
     a `Favorite` exists for `(request.user, item)` delete it, otherwise
     `get_or_create` it; redirect to `item:detail` for that item.
   - `favorite/urls.py` with `app_name = "favorite"`; include it in
     `django_project/urls.py` following the existing include pattern.
   - Done when, against the dev server: a logged-in non-owner toggling the
     POST route saves then unsaves the item and lands back on the item detail
     page; an anonymous request is redirected to `/login/`; a GET to the
     route returns 405; the owner gets 404.

3. [x] Add the save button to the item detail page.
   - `item/views.py` `detail`: pass `is_favorited` (bool) for authenticated
     non-owners and `False` otherwise; no extra query for anonymous users.
   - `item/templates/item/detail.html`: in the non-owner block, a POST form
     with `{% csrf_token %}` to `favorite:toggle`; label "Save item" when not
     saved and "Remove from favorites" when saved; reuse the existing teal
     accent and bordered button classes.
   - Done when: on another user's item the button renders and clicking it
     flips the label; on your own item and while logged out no button renders.

4. [x] Add the saved-items list page and nav link.
   - `favorite/views.py` `@login_required` `saved_list(request)` rendering
     `request.user.favorites.select_related("item", "item__created_by")`;
     template `favorite/list.html` extending `core/base.html` with a card
     grid like `item/items.html`, an empty state ("You haven't saved any
     items yet" plus a Browse link to `item:items`), and a remove (toggle)
     form per card.
   - Route `/favorites/` named `favorite:list`.
   - `core/templates/core/base.html`: add a "Favorites" link next to Inbox,
     visible only when authenticated.
   - Done when: `/favorites/` lists saved items with working remove, shows
     the empty state for a user with none, and the nav link appears only
     when logged in, verified against the dev server.

## Files / areas

- `Puddle/favorite/` - new app: `apps.py`, `models.py`, `views.py`,
  `urls.py`, `migrations/`, `templates/favorite/list.html`
- `Puddle/django_project/settings/base.py` - `INSTALLED_APPS`
- `Puddle/django_project/urls.py` - include `favorite.urls`
- `Puddle/item/views.py` - `detail` passes the favorited flag
- `Puddle/item/templates/item/detail.html` - save/remove button
- `Puddle/core/templates/core/base.html` - nav link

## Data / contracts

- `Favorite`:
  - `user` - FK to `django.contrib.auth.models.User`,
    `related_name="favorites"`, `on_delete=CASCADE`
  - `item` - FK to `item.Item`, `related_name="favorited_by"`,
    `on_delete=CASCADE`
  - `created_at` - `DateTimeField(auto_now_add=True)`
  - `unique_together = ("user", "item")` - the atomic duplicate guard, the
    same approach as `Review`
  - `ordering = ("-created_at",)`
  - `__str__` - readable form like `"<username> saved <item name>"`
- Deleting an item or user cascades to the affected favorites, consistent
  with every FK in the project
- Routes (namespaced, never hardcoded in templates):
  - `favorite:list` - `/favorites/`
  - `favorite:toggle` - `/favorites/item/<int:item_pk>/toggle/`, POST only
- The list and toggle read only through `request.user`; no user identity is
  ever taken from the request body, and the URL's `item_pk` is re-authorized
  server-side (item must exist, owner rejected)
- Toggling is idempotent: an existing row is removed, a missing row is
  created, and the DB unique constraint is the final backstop against races

## Testing

No test command exists in AGENTS.md (every `tests.py` is an empty stub), so
this feature has no automated-test requirement and makes no test claims.
Verify manually against the dev server per the Browser Verification section
of the coding standards: the toggle flow, the detail button states, the list
page and its empty state, and the login redirect. `python manage.py check`
and `migrate` are the only automated checks this spec relies on.

## Notes for the AI

- Follow the `review` app (feature 9) as the structural template: dedicated
  app, function-based views, `@login_required`, server-side `Http404` guards,
  namespaced URLs. Favorites need no cache invalidation service or form.
- Owner guard: saving your own item is rejected with `Http404`, matching
  `review.views.new` and the browse page (which already excludes your own
  items). Un-saving is always allowed for the user who owns the row.
- Items saved before selling remain in the list after `is_sold` flips; the
  list is a plain join read with no sold-state logic.
- The toggle redirects to the item detail page from both the detail button
  and the list remove form. A "return to list" nicety is deliberately not
  built; change it only with user approval.
- No new settings, dependencies, or cache keys; the existing items cache is
  untouched because favorites do not change item data.
- Keep the UI consistent: extends `core/base.html`, white cards on gray,
  teal accent only, Tailwind CDN utility classes, friendly copy.
