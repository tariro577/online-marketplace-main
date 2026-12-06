# Feature: Passage brand foundation and app shell

**From build-plan:** feature 17a
**Status:** verified
**Branch:** `feature/passage-brand-foundation-and-app-shell`

## Goal

Establish the Passage brand and the shared UI foundation: the arch + tag
identity, the editorial-warm token set, a compiled Tailwind build, self-hosted
type, the base layout with desktop and mobile navigation, and reusable form-field
components. Every existing screen inherits the new shell and tokens; the
page-level redesigns land in 17b-17d.

## Design reference

- `blueprint/reference/passage-mark.svg` - canonical arch + tag geometry,
  colors, and proportions.
- `blueprint/context/project-overview.md` §UI/UX - palette, type, and layout
  principles.

No screenshot exists yet. The SVG and the contracts below are the visual target.

**Mark:** 64x64 grid, 6.5px arch stroke, 16px arch radius, tag rotated -12°,
1.8px tag hole, 8px clear space. Forest `#1E3A32` arch, coral `#E15B3D` tag,
paper `#F6F1E8` hole. The 16px favicon drops the tag hole and thickens the arch.

**Type:** Instrument Serif for display, Inter for UI/body. Both self-hosted under
the SIL Open Font License. The web serves woff2 from `static_src/fonts/`; the
Pillow script uses TTF/OTF sources from `assets/fonts/`. Display 64/56/48px, h1
40px, h2 32px, h3 24px, body 16px, small 14px, caption 12px. Display tracking
-0.02em.

**Layout:** 1200px container, 24px gutters, 72px desktop header, 64px mobile top
bar and bottom tab bar. Cards are image-first with 1px lines and restrained
shadows.

## In scope

- Product-facing rename to Passage in templates, meta, README title/intro, email
  sender, Celery app name, and the fee comment.
- Brand assets: arch + tag mark, mono mark, favicon SVG/ICO, Apple touch icon,
  PWA 192/512 icons, OG image 1200x630, and web manifest.
- Compiled Tailwind v4 build with design tokens; self-hosted Instrument Serif +
  Inter; no runtime CDN.
- Base shell: skip link, desktop header, mobile top bar and bottom tabs, footer,
  message toasts, favicon/OG/Twitter/manifest meta.
- Shared component CSS for buttons, fields, cards, badges, avatars, toasts, and
  empty states.
- Form foundation: `StyledFormMixin`, `ui.field` inclusion tag, `_field.html`,
  and application to every full form template.
- A small progressive-enhancement JS file for toast dismissal and password
  visibility.
- `collectstatic` before uWSGI in the Docker `web` service so nginx serves the
  new assets.

## Out of scope

- Page-level redesigns: home, browse, item detail, favorites, auth layout, cart,
  checkout, payment result, orders, dashboard, sold items, inbox/chat,
  notifications, reviews, 404/500, contact (17b-17d).
- Chat `wss://` fix, seed demo data, screenshots, README rewrite (17d).
- Production host/TLS rename (`alizon.com` → `passagemarket.com`), Stripe CLI
  device name, nginx `server_name`, and `prod.py` host changes (item 16).
- New features, model/schema changes, Stripe/auth/business logic changes.
- Dark mode, motion system, illustrations, or a styleguide route.
- Service worker/offline support; the manifest and icons are for home-screen and
  bookmark use only.
- Automated browser tests (no Browser tests command is declared).

## Build loop

`workflow.stepReview` is `feature`; `workflow.checkpointCommits` is `disabled`.
Build all steps in order, run each step's Done when, then present one review
packet for the whole feature. `/complete` creates the final feature commit.

## Build steps

- [x] **1. Static build foundation** - Add root `package.json` with Tailwind v4
  CLI scripts and run `npm install` to generate `package-lock.json`; add
  `node_modules/` to `.gitignore`. Add
  `Puddle/assets/css/input.css` with `@import "tailwindcss";`, `@source` globs
  relative to the stylesheet (`@source "../../**/*.html";` and
  `@source "../../**/*.py";`), `@theme` tokens, and `@layer components`
  definitions. Add `Puddle/static_src/css/fonts.css`,
  `Puddle/static_src/fonts/` (`InstrumentSerif-Regular.woff2`,
  `InterVariable.woff2`, and OFL licenses), `Puddle/assets/fonts/` (TTF/OTF
  sources for the Pillow script, not served), and the built
  `Puddle/static_src/css/app.css`. Add
  `STATICFILES_DIRS = [BASE_DIR / "static_src"]` to `settings/base.py`. Link
  `fonts.css` and `app.css` in `base.html` with `{% static %}`, then remove the
  Tailwind CDN script. Change the Docker `web` command to run
  `python /code/Puddle/manage.py collectstatic --noinput` before uWSGI.
  *Done when:* `npm run build:css` succeeds and `app.css` contains the token
  classes; `manage.py findstatic css/app.css` resolves; `collectstatic` copies
  `css/app.css`, `css/fonts.css`, and `fonts/*.woff2` under
  `Puddle/static/`; the Docker `web` container starts and nginx returns 200 for
  `/static/css/app.css`; no Tailwind CDN script remains; the existing pages
  still render.

- [x] **2. Brand assets** - Add `Puddle/static_src/brand/passage-mark.svg`,
  `passage-mark-mono.svg`, `favicon.svg`, and `site.webmanifest`. Add
  `scripts/generate_brand_assets.py` using Pillow to render the arch + tag mark
  and the OG layout to `favicon.ico` (16/32/48), `apple-touch-icon.png` (180),
  `icon-192.png`, `icon-512.png`, and `og-image.png` (1200x630). Use the
  geometry, colors, and fonts from the design reference; do not hand-edit the
  raster outputs.
  *Done when:* every asset exists at the exact dimensions; the favicon is
  legible at 16px; the OG image shows the mark, "Passage", and "Good things,
  moving on."; `file` or Pillow reports the expected sizes; no asset 404s.

- [x] **3. Base shell** - Replace `core/templates/core/base.html` with the new
  document shell and add `Puddle/core/templates/components/_nav.html`,
  `_mobile_nav.html`, `_footer.html`, and `_messages.html`. Add
  `Puddle/static_src/js/app.js`. Wire the favicon, Apple touch icon, manifest,
  theme-color, description, OG, and Twitter meta. Build the desktop header
  (mark + wordmark, Browse, Sell, global search, inbox, notifications badge,
  favorites, cart count/total, avatar menu with a POST logout) and the mobile
  top bar and bottom tabs (Home, Browse, Sell, Inbox, Profile). Footer links use
  only real routes; no About/Privacy/Terms or Contact links until 17d. Move
  Django messages into a toast region.
  *Done when:* the shell renders at 375/768/1024/1440 with no horizontal
  scroll; the skip link reaches `#main`; keyboard focus is visible; the search
  submits to `/items/?query=...`; cart count/total and the notification badge
  reflect the existing context processors; the avatar menu shows Dashboard,
  Orders, Saved, Inbox, and a working POST logout; anonymous users see Log in
  and Sign up; the mobile tabs navigate correctly; no console errors.

- [x] **4. Form foundation** - Add `StyledFormMixin` to `core/forms.py` and apply it
  to `core.forms.LoginForm`/`SignupForm`, `item.forms.NewItemForm`/
  `EditItemForm`, `conversation.forms.ConversationMessageForm`,
  `review.forms.ReviewForm`, `orders.forms.OrderCreateForm`, and
  `cart.forms.CartAddItemForm`. The mixin sets `input`, `select`, `textarea`,
  `file-input`, or `checkbox` on visible widgets and leaves `HiddenInput`
  untouched. Add `core/templatetags/__init__.py` and `ui.py` with the `field`
  inclusion tag, `money` filter, and `initials` filter. Add
  `components/_field.html`. Update `login.html`, `signup.html`, `logout.html`,
  `item/form.html`, `conversation/new.html`, `review/new.html`, and
  `orders/order/create.html` to use the new field tag and shared button classes.
  Add a password-visibility toggle to the password fields on login and signup.
  Keep non-field error summaries; remove duplicate all-field error lists and the
  dead "Forgot your password?" link.
  *Done when:* every full form renders a label, required marker, widget, help
  text, and associated errors; an invalid login and an invalid signup show
  `aria-invalid` and `aria-describedby`; hidden fields stay hidden; no
  `form.as_p` remains in the listed templates; buttons use the shared classes;
  `manage.py check` passes.

- [x] **5. Product-facing rename** - Update `base.html` title suffix, wordmark,
  footer copy, and meta; `index.html` title to "Good things, moving on"; the
  README title and first paragraph; `orders/tasks.py` to use
  `settings.DEFAULT_FROM_EMAIL`; `settings/base.py` to define
  `DEFAULT_FROM_EMAIL = "Passage <noreply@passagemarket.com>"` and update the fee
  comment; and `django_project/celery.py` to `Celery("Passage")`.
  *Done when:* `rg -n "AliZon" Puddle README.md` returns no product-facing
  matches (historical `blueprint/history/` archives are allowed); the email task
  imports; `manage.py check` passes; the home title reads "Good things, moving
  on | Passage"; `prod.py`, nginx, TLS filenames, and the Stripe device name are
  unchanged.

- [x] **6. Final verification** - Rebuild `app.css`, run `collectstatic`, restart
  the Docker `web` service, and complete the browser pass. Verify the asset
  dimensions, the favicon/OG links, the nav and footer at 375/768/1024/1440, the
  form states, and the absence of console errors.
  *Done when:* `python manage.py check`, `makemigrations --check --dry-run`, and
  `migrate --check` pass in the web container; `collectstatic` reports no
  errors; `/static/css/app.css`, `/static/brand/favicon.ico`, and
  `/static/brand/og-image.png` return 200; the shell and forms pass the manual
  checks; the review packet names the commands and any screenshots captured.

## Files / areas

- New: `package.json`, `package-lock.json`, `Puddle/assets/css/input.css`,
  `Puddle/assets/fonts/`, `Puddle/static_src/css/app.css`,
  `Puddle/static_src/css/fonts.css`,
  `Puddle/static_src/fonts/`, `Puddle/static_src/brand/`,
  `Puddle/static_src/js/app.js`, `Puddle/core/templates/components/_nav.html`,
  `_mobile_nav.html`, `_footer.html`, `_messages.html`, `_field.html`,
  `Puddle/core/templatetags/__init__.py`, `Puddle/core/templatetags/ui.py`,
  `scripts/generate_brand_assets.py`, `blueprint/reference/passage-mark.svg`.
- Changed: `Puddle/core/templates/core/base.html`, `index.html`, `login.html`,
  `signup.html`, `logout.html`, `Puddle/item/templates/item/form.html`,
  `Puddle/conversation/templates/conversation/new.html`,
  `Puddle/review/templates/review/new.html`,
  `Puddle/orders/templates/orders/order/create.html`, `Puddle/core/forms.py`,
  `Puddle/item/forms.py`, `Puddle/conversation/forms.py`,
  `Puddle/review/forms.py`, `Puddle/orders/forms.py`, `Puddle/cart/forms.py`,
  `Puddle/django_project/settings/base.py`, `Puddle/django_project/celery.py`,
  `Puddle/orders/tasks.py`, `docker-compose.yml`, `.gitignore`, `README.md`.

## Data / contracts

### Design tokens (`@theme`)

- Colors: `paper #F6F1E8`, `paper-raised #FBF8F2`, `ink #171512`,
  `ink-secondary #3A362F`, `muted #6F6A61`, `line #DED7CB`, `forest #1E3A32`,
  `forest-hover #2C5247`, `coral #E15B3D`, `coral-hover #C94A2F`,
  `success #2F6B4F`, `warning #B7791F`, `danger #B23A2E`.
- Fonts: `--font-display: "Instrument Serif", Georgia, serif`;
  `--font-sans: "Inter", system-ui, sans-serif`.
- Sizes: `display`, `h1`, `h2`, `h3`, `body`, `small`, `caption`; line heights
  1.05 for display and 1.5 for body.
- Radii: 8/12/16/24px and full. Shadows: only for overlays and toasts; cards use
  1px `line` borders.
- Container 1200px; gutters 24px; section spacing 96px desktop / 64px mobile.

### Component classes

- `.btn`, `.btn-primary` (forest/paper), `.btn-accent` (coral/paper),
  `.btn-secondary` (outline), `.btn-ghost`, `.btn-danger`, `.btn-sm`, `.btn-lg`,
  `.btn-icon`.
- `.field`, `.field-label`, `.field-required`, `.field-help`, `.field-error`,
  `.input`, `.select`, `.textarea`, `.file-input`, `.checkbox`.
- `.card`, `.card-hover`, `.badge`, `.badge-success`, `.badge-warning`,
  `.badge-danger`, `.badge-neutral`, `.avatar`, `.toast`, `.toast-success`,
  `.toast-error`, `.toast-info`, `.empty-state`, `.skip-link`.
- All interactive components use `focus-visible` rings and respect
  `prefers-reduced-motion`.

### `ui.field` tag

`{% load ui %}` then `{% field form.username %}`. It renders a label with
`for="{{ field.id_for_label }}"`, a required marker when `field.field.required`,
the widget through `field.as_widget`, help text with
`id="{{ field.id_for_label }}_help"`, and errors in a `role="alert"` container
with `id="{{ field.id_for_label }}_error"`. When errors exist it adds
`aria-invalid="true"`; when help or errors exist it adds
`aria-describedby` with the applicable IDs space-separated. Hidden fields render
the widget only. Password fields include a `type="button"` toggle with
`data-password-toggle`, `data-target="{{ field.id_for_label }}"`,
`aria-label="Show password"`, and `aria-pressed="false"`; `app.js` switches the
input between `password` and `text` and updates the label/pressed state. Help
text stays escaped; user data is never marked safe.

### Filters

- `money`: `None`/empty → `—`; integers, floats, and decimals → `$1,234.56`
  with two decimals and thousands separators.
- `initials`: `ali_akeem` → `AA`, `Ali` → `A`, empty → `?`; uppercase, at most
  two characters.

### `StyledFormMixin`

Runs after `super().__init__`. For each field, skip `HiddenInput`; otherwise set
`widget.attrs["class"]` to `checkbox` for `CheckboxInput`, `file-input` for
`FileInput`/`ClearableFileInput`, `textarea` for `Textarea`, `select` for
`Select`, and `input` for text-like widgets. Preserve placeholders, rows, and
other attrs. Remove the old `INPUT_CLASSES` constants and per-widget class attrs.

### Navigation

- Desktop header: 72px, sticky, paper/85 with backdrop blur, 1px bottom line,
  1200px container. Brand left; Browse and Sell center-left; global search
  center; inbox, notifications, favorites, cart, and avatar right.
- Search submits `GET /items/` with `name="query"`.
- Cart shows count and `cart.get_total_price|money` only when non-empty.
- Notification badge uses `unread_notification_count`; omit when zero.
- Avatar menu uses initials and links Dashboard, Orders, Saved, Inbox, and Log
  out (POST with CSRF). Anonymous shows Log in and Sign up.
- Mobile: 64px top bar (mark, search link to `/items/`, account link) and a
  64px fixed bottom tab bar (Home, Browse, Sell, Inbox, Profile). Profile goes
  to `/dashboard/` when authenticated and `/login/` otherwise. The main content
  and footer carry bottom padding so the tab bar never covers content.
- Current tab/link may use `aria-current="page"` based on `request.path`; do not
  add new context processors or database queries.

### Assets and static paths

- `static_src/brand/passage-mark.svg` - mark only, transparent.
- `passage-mark-mono.svg` - `currentColor` with a transparent tag hole.
- `favicon.svg` - paper rounded square, forest arch, coral tag.
- `favicon.ico` - 16/32/48.
- `apple-touch-icon.png` - 180x180, paper background.
- `icon-192.png`, `icon-512.png` - forest background, paper arch, coral tag.
- `og-image.png` - 1200x630, paper background, mark, "Passage", tagline.
- `site.webmanifest` - name Passage, short_name Passage, start_url `/`,
  display standalone, background paper, theme forest, 192/512 icons.
- Served CSS: `css/fonts.css` and `css/app.css`; fonts under `fonts/`; JS under
  `js/app.js`. `fonts.css` declares `Instrument Serif` (400) from
  `../fonts/InstrumentSerif-Regular.woff2` and `Inter` (100 900) from
  `../fonts/InterVariable.woff2`, both `font-display: swap`.
  `STATICFILES_DIRS` points at `static_src`; `STATIC_ROOT` stays
  `Puddle/static`.

### Build and Docker

- Root `package.json`: `build:css` and `watch:css` using `@tailwindcss/cli`
  and `tailwindcss` v4. Commit `package-lock.json` and the built `app.css`.
- `input.css` is the source; `static_src/css/app.css` is the committed output.
  `@source` must include all HTML and Python under `Puddle/` so no utility class
  is purged.
- `.gitignore` adds `node_modules/`; `static/` is already ignored, so collected
  output is never committed. `.dockerignore` already excludes `node_modules/`.
- Docker `web` command runs
  `python /code/Puddle/manage.py collectstatic --noinput` before uWSGI so nginx
  serves `/code/Puddle/static/`. `daphne`, `celery`, and the local `runserver`
  flow are unchanged; `runserver` serves `static_src` directly.

### Rename map (product-facing only)

| Surface | Change |
| --- | --- |
| `core/base.html` | Title suffix, wordmark, footer copy, meta → Passage. |
| `core/index.html` | Title → "Good things, moving on". |
| `README.md` | Title and first paragraph → Passage; full rewrite deferred to 17d. |
| `orders/tasks.py` | Use `settings.DEFAULT_FROM_EMAIL` instead of `admin@AliZon.com`. |
| `settings/base.py` | `DEFAULT_FROM_EMAIL = "Passage <noreply@passagemarket.com>"`; fee comment → Passage. |
| `django_project/celery.py` | `Celery("Passage")`. |

Leave `prod.py` hosts, nginx `server_name`, TLS filenames, the Stripe device
name, `docker-compose` host alias, and the `Puddle/` directory name unchanged.

### Accessibility

- Skip link, semantic `header`/`main`/`footer`, visible `focus-visible` rings,
  labelled fields, `aria-invalid`/`aria-describedby` on errors, `role="alert"`
  for errors, `aria-live` toast region, AA contrast, and reduced-motion support.
  Page-level heading hierarchy is fixed in 17b-17d; the shell provides the
  `main` landmark and does not add a duplicate `h1`.
- The mobile bottom bar is keyboard reachable and does not trap focus.

## Testing

No `Verify` command or test runner is declared. Do not invent one.

Baseline observed 2026-10-23 in the Docker `web` container:

- `python manage.py check` - pass.
- `python manage.py makemigrations --check --dry-run` - pass.
- `python manage.py migrate --check` - pass.

Per-step checks:

```bash
npm run build:css

docker compose exec -T -w /code/Puddle web python manage.py check
docker compose exec -T -w /code/Puddle web python manage.py makemigrations --check --dry-run
docker compose exec -T -w /code/Puddle web python manage.py migrate --check
docker compose exec -T -w /code/Puddle web python manage.py collectstatic --noinput

curl -k -I https://127.0.0.1/static/css/app.css
curl -k -I https://127.0.0.1/static/brand/favicon.ico
curl -k -I https://127.0.0.1/static/brand/og-image.png
```

The three `curl` commands must return 200.

- Manual browser pass at 375/768/1024/1440 on `/`, `/items/`, `/items/new/`,
  `/login/`, `/signup/`, `/dashboard/`, and `/cart/`. Check nav, mobile tabs,
  footer, search, forms, password toggles, focus, contrast, no horizontal
  scroll, and no console errors.
- Capture 1440 and 375 screenshots as review evidence when the browser tool is
  available. Do not claim visual evidence that was not captured.

`verification.logicTests` is `when-configured`; there is no runner, so no logic
tests are added. `verification.uiEvidence` is `when-available`; the browser pass
above is the evidence. No automated browser tests are added.

## Notes for the AI

- Preserve every URL, view, model, and Stripe/auth behavior. This is a shell and
  foundation feature, not a business-logic change.
- The content pages keep their current layouts until 17b-17d. The form markup
  and button-class updates in step 4 are allowed; do not redesign home, browse,
  item detail, cart, checkout, dashboard, or inbox here.
- Use `{% static %}` for every asset; no runtime CDN.
- `{% load %}` does not propagate into includes. Every partial that uses
  `{% static %}` loads it itself, and every template that uses `{% field %}` loads
  `ui`.
- `STATICFILES_DIRS` must never include `STATIC_ROOT`. `static_src` is source;
  `Puddle/static` is collected output and is gitignored.
- Build `app.css` before linking it, and remove the CDN only after the compiled
  stylesheet renders the existing pages.
- The form mixin is the single source of widget classes. Do not reintroduce
  per-widget `INPUT_CLASSES`.
- The `field` tag must keep labels associated and errors announced. Never mark
  help text or user data safe.
- Use the existing cart and notification context processors. Do not add a query
  just for a nav badge; omit a count when it is unavailable.
- Logout is a POST form with CSRF, as it is today.
- Keep the mobile bottom bar clear of content with main/footer bottom padding.
- The mark must stay legible at 16px; simplify the favicon rather than shrinking
  detail.
- Fonts are SIL OFL; include both license files. `font-display: swap`.
- The raster assets are generated by the Pillow script; do not hand-edit them.
  Keep the SVG as the canonical geometry.
- The production host/TLS rename and `Puddle/` directory rename are out of
  scope. Do not touch `alizon.com` hosts, nginx names, TLS filenames, or the
  Stripe device name.
- If a step's diff grows too large to review, split it rather than bundling page
  redesigns.
- Record only commands and screenshots actually observed.


## Independent review

**Status:** passed
**Target commit:** 7cfaea299c69329e8ac273a7bc0a458bbf6fab12
**Base commit:** e76379d622b4e27453659d087b4190b9fa08d76f
**Base ref:** main
**Spec hash:** 9124855e6c88812a3a4cb09f81305196b04301e8445dfff21a1c6c581eaa059d
**Prepared by:** opencode
**Builder model:** Caimex2/deepseek-ai/DeepSeek-V4-Flash
**Requested reviewer:** opencode
**Requested model:** Caimex2/deepseek-ai/DeepSeek-V4-Flash
**Requested execution:** automatic
**Requested at:** 2026-10-23T21:04:52Z
**Workflow:** regular
**Check required:** no
**Reviewer adapter:** opencode
**Reviewer model:** Caimex2/deepseek-ai/DeepSeek-V4-Flash
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Reviewed at:** 2026-10-23T21:16:48Z
**Scope:** current
**Lenses:** quality, security, performance, tests
**Verdict:** passed
**Check result:** not-required

## Commands

- `git rev-parse HEAD`, `git rev-parse main`, `git merge-base main HEAD`: pass (target, base, and merge base match the request)
- `shasum -a 256 blueprint/context/current-feature.md`: pass (matches `Spec hash`)
- `docker compose exec -T -w /code/Puddle web python manage.py check`: pass
- `docker compose exec -T -w /code/Puddle web python manage.py makemigrations --check --dry-run`: pass
- `docker compose exec -T -w /code/Puddle web python manage.py migrate --check`: pass
- `docker compose exec -T -w /code/Puddle web python manage.py findstatic css/app.css css/fonts.css fonts/InterVariable.woff2 brand/favicon.ico brand/og-image.png`: pass
- `node_modules/.bin/tailwindcss -i ./Puddle/assets/css/input.css -o <temp>/app-check.css --minify` then `shasum -a 256`: pass (byte-identical to the committed `Puddle/static_src/css/app.css`)
- `curl -k -s -I -H 'Host: alizon.com' https://127.0.0.1/static/css/app.css` (also `brand/favicon.ico`, `brand/og-image.png`, `brand/site.webmanifest`): pass (all 200; the manifest is `application/octet-stream`, F-28)
- `curl -k -s -H 'Host: alizon.com'` GET probes for `css/fonts.css`, `brand/favicon.svg`, `fonts/InterVariable.woff2`, `js/app.js`, and pages `/`, `/login/`, `/signup/`, `/items/`, `/cart/`, `/items/new/`, `/dashboard/`: pass (assets 200; pages 200 except `/items/new/` and `/dashboard/`, which return the expected 302 login redirects)
- Django `render()` probe of the base shell, nav, mobile nav, footer, messages, and the four form templates, plus `{% field %}`, `money`, and `initials`: pass
- `docker compose exec -T web ps -ef`: pass (diagnostic; uWSGI is a child of `sh`, F-29)
- `python3` WCAG contrast calculation for the new token pairs: pass (ratios recorded, F-30)
- `sips` and `file` on the brand assets: pass (expected dimensions and ICO frames)
- `python manage.py test` / any `Verify`, lint, typecheck, security, performance, or browser-test command: unavailable (see Remaining risk)

## Evidence

- Freshness: `HEAD` 7cfaea2 equals `Target commit`; `main` still produces merge base e76379d equal to `Base commit`; the spec SHA-256 matches; only `blueprint/context/review.md` and `blueprint/context/findings.md` differ from the target.
- `Puddle/static_src/css/app.css` (49,002 bytes, Tailwind v4.3.3) is byte-identical to a fresh build of `Puddle/assets/css/input.css` (sha256 `76174aca...`). The running web container's `collectstatic` output contains `css/app.css`, `css/fonts.css`, `fonts/*.woff2`, and `brand/*`, and `findstatic` resolves all of them. The nginx `/static/` alias points at `/code/Puddle/static/`.
- Live shell: `<title>Good things, moving on | Passage</title>`, the description, theme-color, favicon, apple-touch-icon, manifest, OG, and Twitter tags, an https `og:image`, the skip link, and no `AliZon` text. `/` returns 200.
- Brand assets: `apple-touch-icon.png` 180x180, `icon-192/512` 192/512, `og-image.png` 1200x630, `favicon.ico` with 16/32/48 frames, both WOFF2 files valid, both OFL license files present. The 16px ICO frame was extracted and viewed: legible, with the tag hole no longer visible at that size.
- Form foundation: the `{% field %}` tag renders the widget HTML unescaped, a label bound by `for`/`id`, the required marker, help and error IDs, `aria-invalid` and a space-separated `aria-describedby` when invalid, and the password toggle with `data-password-toggle`, `aria-label`, and `aria-pressed`; login/signup non-field `described_by` wiring is present. `money` renders `$1,234.50`, the em-dash placeholder, and `$0.00`; `initials` renders `AA`, `A`, and `?` as specified.
- All base pages and the four form templates render without template errors; `item/form.html` gets the expected "New Item" and "Edit Item" titles from the view.
- Product rename: no `AliZon` in product files (only stale `.pyc` caches), no Tailwind CDN, no `form.as_p`, no `INPUT_CLASSES`; the logout control is a POST form with CSRF. `orders.tasks` imports, `DEFAULT_FROM_EMAIL` is `Passage <noreply@passagemarket.com>`, and the Celery app name is `Passage`.
- `SignupForm` username is still validated by the model (`max_length=150` and `UnicodeUsernameValidator`), so the new help text is accurate.
- Security: the delta adds no authentication, authorization, injection, secret-handling, or data-exposure path. Help text, errors, and user data stay escaped, the search value is escaped, and logout is POST with CSRF. No findings.
- Performance: the shell reuses the existing cart and notification context processors and adds no new query; assets are self-hosted and the two fonts are preloaded. No findings. No profiling command exists.
- Tests: no runner is declared and the spec says not to add one, so no automated coverage was added. No findings.
- Existing ledger entries F-01 through F-27 describe prior work items and were left untouched; they were not used as this review's checklist.

## Findings

- F-28 [P2] open - PWA manifest is served as `application/octet-stream`, so browsers may ignore it
- F-29 [P2] open - The new `sh -c` web command leaves uWSGI as a child of PID 1, so it never receives SIGTERM
- F-30 [P2] open - Accent buttons, input placeholders, and the warning badge miss the AA contrast contract
- F-31 [P3] open - Home links and manifest icon paths are hardcoded instead of using named URLs and `STATIC_URL`
- F-32 [P3] open - New OG/Twitter titles use an em dash, against the project writing standard
- Security, performance, and tests lenses: no findings.
- No P0 or P1 finding is `open` or `fixed`; the prior-work P1 entries F-03 and F-13 remain `unverified`.

## Remaining risk

- No test runner or `Verify` command (`python manage.py test` is not declared; every app's `tests.py` is a stub): unavailable. The new `money`/`initials` filters and `StyledFormMixin` have no automated coverage.
- No lint, typecheck, static-analysis, dependency/security-scan, or performance-profiler command is declared: unavailable.
- No browser test harness (`Browser tests` is not declared): the 375/768/1024/1440 layout, focus visibility, horizontal-scroll, in-browser contrast, and console-error checks were not independently re-run. No shell screenshots were identified; the prior `.playwright-mcp` captures belong to a Stripe flow and were not treated as shell evidence.
- The exact `npm run build:css` (which writes the tracked `app.css`) was not run; an equivalent build to a temp path matched byte-for-byte. `collectstatic` was not re-run by the reviewer; the running web container's collected output was verified instead.
- PWA installability was not exercised; F-28 rests on the response `Content-Type` and the manifest MIME requirement.
- `docker stop` and graceful shutdown were not exercised; F-29 rests on the process tree.
- Design-fidelity note: the 16px favicon raster keeps the source tag hole and arch weight rather than the design note's simplified 16px variant. The extracted 16px frame is legible, so this is a note, not a defect.
- The prior-work ledger entries F-01 through F-27 were not re-reviewed or closed in this pass.
