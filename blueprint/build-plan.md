# Build Plan

> One of the two planning docs you provide. Write it directly, develop it through
> any AI conversation, or optionally run `/discovery`. Keep the items high-level
> even when `project-plan.md` is detailed; later `/feature` specs hold the depth
> for each build item.

The features that make up this project, high level and in rough build order, one
line each, no detail (that comes per feature). Rough is fine at first, but before
`/overview` runs this file should be shaped into a checkbox list the build loop
can track.

Keep it as a checklist. Run `/feature` with no number to spec the **next
unchecked** item, or `/feature 3` / `/feature "login"` to pick a specific one.
Completed features get checked off here, so the build plan doubles as your
progress tracker. A big item gets split into sub-items (4a, 4b, etc.) when you
spec it.

## Continuing after the initial build

This is a living roadmap, not a plan that freezes when the first release is
done. Keep completed items checked, then append new unchecked features as the
project grows. Optional milestone headings such as `## MVP` and `## Post-MVP`
keep a longer plan readable without changing how `/feature` finds the next
unchecked item.

Do not renumber completed features because their archived specs refer back to
those numbers. Continue with the next unused number. If a new feature materially
changes the product direction, users, data, stack, monetization, UI/UX, or
deployment, update the relevant part of `project-plan.md` too. Then re-run
`/overview` before spec'ing the feature.

You can edit this file directly or ask the AI to start a new feature by name. If
`/feature "team workspaces"` does not match an existing item, it will propose the
new build-plan line and any necessary project-plan changes, wait for approval,
refresh the overview, and then write the feature spec.

Scaffolding the app (create-next-app, etc.) and prototyping the look are
pre-build steps, not features (see the README), so don't list them here. Start
with your first real slice of functionality.

## Shipped (already built, before this Blueprint was adopted)

- [x] 1. **Accounts** - signup, login, logout
- [x] 2. **Item listings** - create, edit, delete, and browse items; keyword
  search and category filter
- [x] 3. **Seller dashboard** - a logged-in user's view of their own listings
- [x] 4. **Cart** - session-based add/remove of items
- [x] 5. **Order creation** - build an `Order` + `OrderItem`s from the cart
- [x] 6. **Stripe checkout** - Checkout Session, success/cancel pages, webhook
  that marks an order paid and its items sold
- [x] 7. **Order confirmation email** - async via Celery + RabbitMQ on order
  creation
- [x] 8. **Real-time chat** - per-item buyer/seller conversation over
  WebSockets (Channels + Redis), with an inbox

## Post-MVP (portfolio roadmap)

- [x] 9. **Seller ratings & reviews** - buyer leaves a rating/review on a
  seller after a completed order; shown on the seller's items and dashboard
- [x] 10. **Favorites / saved items** - buyers can save an item and see a
  personal saved-items list
- [x] 11. **Order history & status** - a buyer-facing "my orders" view and a
  seller-facing "sold items" view, both reflecting real order/payment status
- [x] 12. **Notifications** - in-app (and/or email) notice for a new message or
  an order status change
- [x] 13. **Seller payouts (Stripe Connect)** - onboard sellers with a
  connected Stripe account and split each Checkout payment (platform fee +
  seller payout), replacing the current all-to-platform flow
- [x] 14. **Admin moderation** - flag or remove a listing, suspend a user
  account
- [x] 15. **Automated test coverage** - replace the empty `tests.py` stub in
  each app with real unit tests for cart totals, order creation, and the Stripe
  webhook's order/item state transitions
- [ ] 16. **Deployment readiness** - pick and configure a managed host for the
  multi-service stack (Postgres, Redis, RabbitMQ, web, daphne, celery), move
  `SECRET_KEY` and other hardcoded settings to environment variables, and
  verify the production build
- [ ] 17. **Passage brand and UI refresh** - rename the product to Passage and
  replace the AliZon look with an editorial-warm, responsive, accessible design
  system across every screen, ready to showcase.
  - [x] 17a. **Brand foundation and app shell** - Passage name and tagline,
    arch + tag identity, favicon/OG/PWA assets, compiled Tailwind v4 tokens,
    Instrument Serif + Inter, base layout, nav/footer, and form-field components.
  - [x] 17b. **Discovery pages** - home landing page, browse with filters, sort,
    and pagination, item detail with seller card, and favorites.
  - [x] 17c. **Commerce and account pages** - auth, cart, checkout, payment
    result, order history, dashboard, and sold items.
  - [x] 17d. **Messaging, notifications, reviews, and error pages** - inbox,
    chat, new conversation, notifications, the review form, and 404/500 pages.
  - [ ] 17e. **Showcase polish** - seed demo data, screenshots, and README.

## Format

Use checkboxes. Each item should be a feature-sized outcome, not a loose task or
a whole product area.

Good:

- [ ] 1. **Skill submission** - upload a skill package and save its metadata
- [ ] 2. **Validation result** - run checks and show pass/fail status for a skill
- [ ] 3. **Directory listing** - browse and filter published skills
- [ ] 4. **Deployment readiness** - configure Render or Vercel and verify the
  production build

Avoid:

- Upload stuff
- Database
- Make it look nice
- Auth, billing, dashboard, validation, and deploy

If your first pass is just rough bullets, that is okay. Run `/overview` after
filling both planning docs; it will flag plan-shape problems and can propose a
cleaned-up checkbox version before generating the project overview.
