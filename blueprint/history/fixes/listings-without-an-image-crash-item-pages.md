# Fix: Listings without an image crash item pages

**Type:** Fix

**Status:** verified

**Branch:** fix/listings-without-an-image-crash-item-pages

## The problem

`Item.image` is optional (`ImageField(blank=True, null=True)`), but seven
templates render `{{ item.image.url }}` with no guard. Accessing `.url` on an
empty `FieldFile` raises `ValueError`, so any page that lists an item without an
image returns a 500 error for every visitor. The affected templates are:

- `core/templates/core/index.html:14` (home)
- `item/templates/item/items.html:42` (browse)
- `item/templates/item/detail.html:9` and `:99` (item page, related items)
- `dashboard/templates/dashboard/index.html:48`
- `favorite/templates/favorite/list.html:15`
- `conversation/templates/conversation/detail.html:9`

Two ways to reach this state:

- **New since 17a (`e9eb5b9`):** `EditItemForm` lost its `FileInput` override,
  so the image field fell back to Django's `ClearableFileInput`. That widget
  renders a "Clear" checkbox, and one tick removes an existing listing's image.
- **Pre-existing:** `NewItemForm` never required an image, so a listing can be
  created without one.

The cart and payment summary pages already guard the image, but their fallback
`static "img/no_image.png"` does not exist, so it 404s:

- `cart/templates/cart/detail.html:28`
- `payment/templates/payment/process.html:27`

## The fix

1. **Prevent it:** make the image required on both item forms, with a plain
   `FileInput` (no "Clear" checkbox).
   - Django's `FileField.clean` keeps the stored file when an edit uploads no new
     file, so editing an item without re-uploading still works.
   - A legacy item without an image must get one on its next edit.
   - Product decision for review: every listing needs a photo.
2. **Tolerate it:** add one source of truth for the displayed image.
   - `Item.image_url` returns `self.image.url` when a file is set, and otherwise
     the static Passage mono mark `brand/passage-mark-mono.svg`.
   - Every template that shows an item image uses `image_url`. That covers the
     seven unguarded sites above plus the two broken `no_image.png` fallbacks.

Must not break:

- Creating and editing items with images.
- Image upload (`enctype` stays in place).
- The `StyledFormMixin` `file-input` class.
- The payouts, cart, and checkout flows.

**Implementation note:** `favorite/list.html` already had an `{% if %}` guard
with a grey "No image" box, so it never crashed. The guard was removed so
favorites show the same mark as every other page.

**Note for the 17b-17d redesigns:** new item-image markup should use
`item.image_url` rather than `item.image.url`.

## Build steps

- [x] **1. Require an image on the item forms.**
  - In `item/forms.py`, set `image` to a required `forms.ImageField` using
    `forms.FileInput` on `NewItemForm` and `EditItemForm`.
  - **Done when:**
    - The edit form renders no `image-clear` checkbox.
    - Submitting the new-item form without an image shows a field error and
      creates nothing.
    - Editing an existing item without uploading a file keeps its image.
    - Uploading a new file replaces the image.

- [x] **2. Image fallback everywhere it is displayed.**
  - Add an `image_url` property to `item.models.Item` (no migration; it is not a
    field).
  - Replace each `.image.url` render and each `no_image.png` fallback listed
    under The problem with `image_url`.
  - **Done when:**
    - `grep` finds no `image.url` and no `no_image.png` in any template.
    - With an item whose `image` is empty, these pages return 200 and show the
      mark: home, browse, item detail (including related items), dashboard,
      favorites, conversation detail, cart, and payment summary.

## Verify

- `python manage.py check` and `makemigrations --check --dry-run` pass, with no
  migration expected.
- Scratch probe, with Django's test client against a test database:
  - **Forms:** no clear checkbox, new item rejected without an image, edit keeps
    the image.
  - **Pages:** each page listed above returns 200 with an image-less item and
    renders the mark URL.
- In the browser (Docker stack):
  1. Log in as `seller1`.
  2. Open an item's Edit page. There is no "Clear" checkbox.
  3. Save without choosing a file. The image is still shown.
  4. Open New Item and submit without a photo. You get a "This field is
     required" error.
- No test runner is declared, so there are no committed tests (build-plan
  item 15).
