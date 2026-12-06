# Fix: Browse-listing cache never invalidated on item write

**Type:** Fix
**Status:** verified
**Branch:** fix/browse-listing-cache-invalidation
**Fixes:** F-01

## The problem

`Puddle/item/views.py`:

- `items()` (line 17) caches browse results under
  `f"all_items_{query}_{category_id}_{request.user.id}"`, keyed by every
  combination of search query, category, and viewing user.
- `new()` (line 86), `delete()` (line 108), and `edit()` (line 124) each try to
  invalidate that cache by calling
  `cache.delete(f"user_{request.user.id}_all_items")` - a string that never
  matches any key `items()` actually wrote.

`cache.delete()` on a nonexistent key is a silent no-op, so every create,
edit, and delete leaves the old cached browse page(s) in place for up to the
300-second timeout: a just-created item can be missing from `/items/`, a
just-deleted item can still show as available, and a just-edited item (price,
name, sold status) can show stale data.

The write paths don't have the `query`/`category_id` axes available to
reconstruct every matching read key, so mirroring the read key exactly isn't
practical - a version-tag approach is the right fix here.

## The fix

Replace the per-combination timed cache with a version-tagged cache key:

- Add a small helper, e.g. `_items_cache_version()` in `item/views.py`, that
  reads an integer from `cache` under a fixed key (`"items_cache_version"`),
  defaulting to `1` when unset.
- Fold that version into the `items()` read key:
  `f"all_items_{version}_{query}_{category_id}_{request.user.id}"`.
- On every write path that currently does the mismatched
  `cache.delete(f"user_{request.user.id}_all_items")` - `new()`, `delete()`,
  `edit()` - replace that call with bumping the version instead (e.g.
  `cache.incr("items_cache_version")`, initializing it first if `incr` raises
  because the key doesn't exist yet). One bump invalidates every cached
  query/category/user combination at once, without needing to enumerate them.
- Leave the unrelated `item_{item.id}_related_items` cache (read in `detail()`,
  deleted in `edit()`) as-is - it's already correctly keyed and correctly
  invalidated; not in scope for F-01.
- Must not break: anonymous browsing (`request.user.id` is `None` for
  `AnonymousUser` - already handled today, keep it working), and the
  `categories` cache (separate key, untouched by this fix).

## Build steps

- [x] In `Puddle/item/views.py`, add the version-tag helper, use it in
  `items()`'s cache key, and swap the three mismatched `cache.delete(...)`
  calls in `new()`, `delete()`, and `edit()` for the version bump.
  **Done when:** creating, editing, or deleting an item immediately changes
  what `/items/` returns (no stale cache_key mismatch), and anonymous/browse
  flows still work without error.

## Verify

Implemented as specified:

- `Puddle/item/views.py`: added `ITEMS_CACHE_VERSION_KEY`,
  `_items_cache_version()`, `_bump_items_cache_version()`; `items()`'s cache
  key now folds in the version; `new()`, `delete()`, `edit()` call
  `_bump_items_cache_version()` in place of the dead
  `cache.delete(f"user_{request.user.id}_all_items")`.
- `ast.parse` over `item/views.py`: pass (no syntax errors).
- No `Verify` command is declared in `AGENTS.md` (no test runner or linter
  configured project-wide yet), and Django is not installed in this
  environment, so no further automated gate exists to run.
- **Not run:** live browser verification (create/edit/delete an item and
  confirm `/items/` reflects it immediately) - starting the dev server was not
  authorized in this session. `verification.uiEvidence` is `when-available`,
  not `required`, so this did not block completion. Recommended manual check
  before relying on this in production:
  - Log in, open `/items/` to prime the cache.
  - Create/edit/delete an item, reload `/items/` - the change should appear
    immediately instead of after the old cache timeout.
  - Confirm logged-out browsing of `/items/` still works with no errors.
