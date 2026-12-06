# Project Plan

## 1. Problem - What problem are we solving?

Selling used or handmade goods peer-to-peer today means stitching together
disconnected tools: a listing on one app, a chat thread on another, and cash or
an untracked bank transfer to actually get paid. Buyers can't verify a seller is
real before handing over money, and sellers have no single place to list an
item, negotiate with an interested buyer, and get paid securely once it sells.

**Passage** is a self-contained marketplace that keeps the whole transaction in
one place: browse and list items, message the other side in real time, and pay
or get paid through a real checkout - no external chat app, no cash handoff, no
guessing whether the other person is trustworthy.

> This project was originally built as a learning exercise and is being
> reframed here as a portfolio piece: a complete, realistic marketplace product
> rather than a tutorial app. The sections below describe where it's going, not
> just what already exists.

## 2. Users - Who is this for?

- **Casual sellers** - people clearing out belongings, hobbyists selling
  handmade items, or small-scale resellers who want a lightweight listing flow
  without running their own storefront.
- **Budget-conscious buyers** - people looking for secondhand or niche goods at
  a lower price than retail, who want to message a seller directly before
  committing to a purchase.

This is a general secondhand-goods marketplace (in the spirit of eBay/Depop),
not a hyperlocal or campus-only platform - there's no location/pickup feature in
the current build. `> TODO (confirm)`: if a local-pickup angle is wanted later,
that's a real scope change and belongs in `build-plan.md` as a new feature, not
a rewrite of this section.

## 3. Features - What does the MVP need?

Already shipped (see `build-plan.md` for the checked list):

- Account signup / login / logout
- Create, edit, delete, and browse item listings, with category filter and
  keyword search
- A per-user dashboard of items the user has listed
- A session-based cart (add / remove items)
- Order creation from the cart
- Stripe Checkout for payment, with a webhook that marks the order paid and the
  purchased items sold
- An async confirmation email on order creation (Celery + RabbitMQ)
- Real-time, per-item buyer <-> seller chat over WebSockets (Django Channels +
  Redis), with a conversation inbox
- Seller ratings and reviews after a completed sale
- Saved/favorited items
- Buyer order history and seller sold-items views
- In-app notifications for messages and order updates
- Seller payouts through Stripe Connect Express, with a 10% platform fee

Planned next (drives the unchecked items in `build-plan.md`):

- Basic admin moderation (flag/remove a listing, suspend a user)
- Automated test coverage
- Deployment readiness
- Passage brand and UI refresh (build-plan item 17)

## 4. Data - What are we storing?

- **Users** - Django's built-in auth user (username, email, password)
- **Category** - name
- **Item** - name, description, price, image, category, sold flag, owner, created_at
- **Cart** - session-scoped, not a DB model (item id -> quantity, held in the
  session)
- **Order / OrderItem** - buyer contact + shipping fields, paid flag, Stripe
  charge id, line items with price/quantity snapshot at purchase time
- **Conversation / ConversationMessage** - one conversation per item per pair of
  members, with an ordered message history
- **Review** - order, seller, reviewer, 1-5 rating, optional comment; unique per
  (order, seller)
- **Favorite** - user <-> item join, unique per pair
- **Notification** - recipient, kind (message/order paid/item sold), optional
  actor/conversation/order, read flag
- **SellerAccount** - a seller's Stripe Connect Express account and synced
  capability flags
- **SellerPayout** - one seller's share of one paid order, with gross, fee, net,
  currency, status, transfer id, and error code

## 5. Tech - What stack are we using?

- **Backend**: Django 5.1 (Python 3.12)
- **Database**: PostgreSQL in production, SQLite for local dev
- **Cache / Channels layer**: Redis
- **Real-time**: Django Channels + Daphne (ASGI) for WebSocket chat
- **Async tasks**: Celery + RabbitMQ (order-confirmation email today; the same
  pipeline is the natural home for future notification/digest jobs)
- **Payments**: Stripe (Checkout Sessions + webhooks)
- **Frontend**: Django templates + Tailwind CSS v4 compiled build with design
  tokens; self-hosted Instrument Serif + Inter; no runtime CDN dependency
- **Serving**: uWSGI (HTTP) + Daphne (ASGI) behind Nginx, orchestrated with
  Docker Compose (`db`, `cache`, `web`, `daphne`, `nginx`, `rabbitmq`, `celery`,
  plus a `stripe-cli` container for local webhook forwarding)

`> TODO (confirm)`: `settings/base.py` hardcodes `SECRET_KEY` and defaults
`DEBUG = True`; `prod.py` overrides `DEBUG` but reuses the same key. Worth a
dedicated hardening pass (move the key to an env var, generate a fresh one)
before this ever sees real traffic - flagged here, not assumed already handled.

## 6. Monetize - How will this make money?

Positioned as a **transaction-fee marketplace**: Passage keeps **10%** of each
seller's item subtotal, and the rest is transferred to the seller's connected
Stripe account. The split is implemented in the `payment` app: sellers onboard
through Stripe Connect Express, Checkout collects the buyer's payment once, and
the webhook creates one transfer per seller. `PLATFORM_FEE_PERCENT = 10` in
`settings/base.py` is the single fee constant, and Stripe processing fees are
paid from the platform balance.

## 7. UI/UX - How should this look and feel?

Passage uses an **editorial-warm** system: paper and off-white surfaces,
near-black ink, deep forest green, and a coral accent. Display type is
Instrument Serif; UI and body type is Inter. Layouts are image-first and
generous with whitespace, with thin rules and restrained shadows instead of
heavy cards.

- Shared design tokens for color, type, spacing, radii, and elevation; no
  runtime Tailwind CDN.
- Component partials for buttons, fields, cards, badges, avatars, stars, tabs,
  tables, toasts, and empty states.
- Responsive from 375px up, with a desktop header and a mobile bottom tab bar.
- Keyboard accessible with visible focus, AA contrast, labelled fields, and
  reduced-motion support.
- Copy is warm, concise, and human. Avoid "seamless platform" language; use
  specific verbs and short sentences.

## 8. Deployment - Where and how will this ship?

Already containerized for self-hosting: `docker-compose.yml` defines Postgres,
Redis, RabbitMQ, the Django/uWSGI app, Daphne (ASGI), Nginx, and Celery. The
deployment target is `passagemarket.com`; the current code still references
`alizon.com` in `prod.py`, Nginx, and the TLS filenames until the Passage rename
lands.

`> TODO (confirm)`: no managed hosting target (Render/Vercel/etc.) has been
chosen yet. Given the multi-service Docker Compose setup (Postgres, Redis,
RabbitMQ, ASGI + WSGI processes), a container-native host (e.g. Render with
multiple services) fits better than a serverless target like Vercel. Revisit
with `/release` once the portfolio feature set is closer to done.
