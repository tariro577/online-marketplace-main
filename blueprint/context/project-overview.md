# Passage - Project Overview

<!-- blueprint:source-hash bfd8e8740cf19288e035d881e8afbb7129abdd1b2b6fe570d1b5f517ba679657 -->

> A peer-to-peer marketplace where listing, real-time chat, Stripe checkout, and
> seller payouts happen in one place.

## Problem

Selling used or handmade goods peer-to-peer usually means stitching together a
listing app, a separate chat app, and cash or an untracked transfer. Buyers
can't verify a seller before paying, and sellers have no single place to list,
negotiate, and get paid securely. Passage keeps the whole transaction in one
product.

## Users

- **Casual sellers** - clearing out belongings or selling handmade items; need a
  lightweight listing flow, direct messages, and a reliable payout.
- **Budget-conscious buyers** - looking for secondhand or niche goods; need
  search, seller context, a way to ask questions, and secure checkout.
- **Anonymous visitors** - can browse, search, and view item detail; must sign
  in to list, message, favorite, buy, review, or connect payouts.

## Features

1. **Accounts** (shipped) - signup, login, logout.
2. **Item listings** (shipped) - create, edit, delete, browse; keyword search and
   category filter.
3. **Seller dashboard** (shipped) - a user's own listings and sold items.
4. **Cart** (shipped) - session-based add, update quantity, remove.
5. **Order creation** (shipped) - builds an order and line items from the cart.
6. **Stripe checkout** (shipped) - Checkout Session, success/cancel pages, and a
   webhook that marks the order paid and its items sold.
7. **Order confirmation email** (shipped) - async Celery + RabbitMQ task on order
   creation.
8. **Real-time chat** (shipped, headline) - per-item buyer/seller conversation
   over Channels + Redis, with an inbox.
9. **Seller ratings and reviews** (shipped) - a buyer rates a seller after a paid
   order.
10. **Favorites** (shipped) - save and remove items from a personal list.
11. **Order history and sold items** (shipped) - buyer and seller views of orders
    and payout status.
12. **Notifications** (shipped) - in-app message and order notices with unread
    counts.
13. **Seller payouts (Stripe Connect)** (shipped, headline) - Express onboarding,
    a 10% platform fee, and one transfer per seller.
14. **Admin moderation** (planned) - flag or remove a listing, suspend a user.
15. **Automated test coverage** (planned) - real tests for cart totals, order
    creation, and webhook state transitions.
16. **Deployment readiness** (planned) - managed host, env-var secrets, and
    production verification.
17. **Passage brand and UI refresh** (planned) - rename to Passage and rebuild
    every screen with the editorial-warm system.
    - **17a Brand foundation and app shell** - name/tagline, identity,
      favicon/OG/PWA, compiled Tailwind tokens, type, base layout, nav/footer,
      and fields.
    - **17b Discovery pages** - home, browse with filters/sort/pagination, item
      detail, and favorites.
    - **17c Commerce and account pages** - auth, cart, checkout, payment result,
      orders, dashboard, and sold items.
    - **17d Messaging and showcase polish** - inbox/chat, notifications, reviews,
      404/500, seed data, screenshots, and README.

## Data model

### User (Django auth)

- `username`, `email`, `password` (hash) - standard auth.
- Related: `items`, `orders`, `conversations`, `favorites`, `notifications`,
  `reviews_written`, `reviews_received`, `seller_account`, `payouts`.

### Category

- `name` (CharField 255), ordered by name.
- One-to-many `items`.

### Item

- `category` FK -> Category (CASCADE, related `items`).
- `name` (CharField 255).
- `description` (TextField, blank/null).
- `price` (FloatField) - current money field; see Open questions.
- `image` (ImageField, upload_to `items_images`, blank/null).
- `is_sold` (Boolean, default False) - source of truth for purchasability.
- `created_by` FK -> User (CASCADE, related `items`).
- `created_at` (DateTime, auto).
- Related: `conversations`, `favorited_by`, `order_items`.

### Cart (session, no DB table)

- Stored in the session under `CART_SESSION_ID` (`cart`):
  `{item_id: {"quantity": int, "price": str}}`.
- `add`, `remove`, `clear`, `__len__`, `get_total_price`.
- Price is snapshotted when added.

### Order

- `user` FK -> User (SET_NULL, null/blank, related `orders`) - buyer.
- `first_name` (50), `last_name` (50), `email` (EmailField), `address` (250),
  `postal_code` (20), `city` (100).
- `created`, `updated` (auto).
- `paid` (Boolean, default False) - only the Stripe webhook writes it.
- `stripe_id` (CharField 250, blank) - Stripe PaymentIntent id used by the
  webhook and the payout lookup.
- `get_total_cost()`, `get_stripe_url()`.
- Related: `items`, `payouts`, `notifications`, `reviews`.

### OrderItem

- `order` FK -> Order (CASCADE, related `items`).
- `product` FK -> Item (CASCADE, related `order_items`).
- `price` (Decimal 10,2) - snapshot at purchase.
- `quantity` (PositiveInteger, default 1).
- `get_cost()`.

### Conversation

- `item` FK -> Item (CASCADE, related `conversations`).
- `members` M2M -> User (related `conversations`).
- `created_at`, `modified_at`; ordered by `-modified_at`.
- Related: `messages`, `notifications`.

### ConversationMessage

- `conversation` FK -> Conversation (CASCADE, related `messages`).
- `content` (TextField).
- `created_by` FK -> User (CASCADE, related `created_messages`).
- `created_at` (auto).

### Review

- `order` FK -> Order (CASCADE, related `reviews`).
- `seller` FK -> User (CASCADE, related `reviews_received`).
- `reviewer` FK -> User (CASCADE, related `reviews_written`).
- `rating` (PositiveSmallInteger, 1-5).
- `comment` (TextField, blank).
- `created_at`.
- Unique `(order, seller)`.

### Favorite

- `user` FK -> User (CASCADE, related `favorites`).
- `item` FK -> Item (CASCADE, related `favorited_by`).
- `created_at`.
- Unique `(user, item)`.

### Notification

- `recipient` FK -> User (CASCADE, related `notifications`).
- `kind` choices: `message`, `order_paid`, `item_sold`.
- `actor` FK -> User (SET_NULL, null/blank).
- `conversation` FK -> Conversation (CASCADE, null/blank).
- `order` FK -> Order (CASCADE, null/blank).
- `is_read` (Boolean, default False), `created_at`, `updated_at`.
- Unique: one unread message notice per `(recipient, conversation)`; one order
  notice per `(recipient, order, kind)`.

### SellerAccount

- `user` OneToOne -> User (CASCADE, related `seller_account`).
- `stripe_account_id` (CharField 255, unique) - the `acct_...` id.
- `transfers_active` (Boolean, default False) - the purchase gate.
- `payouts_enabled`, `details_submitted` (Boolean).
- `created`, `updated`.

### SellerPayout

- `order` FK -> Order (CASCADE, related `payouts`).
- `seller` FK -> User (PROTECT, related `payouts`).
- `stripe_account_id` (CharField 255) - destination snapshot.
- `gross_amount`, `fee_amount`, `amount` (PositiveInteger, USD cents; `amount` is
  net).
- `currency` (CharField 3, default `usd`).
- `status` choices `pending` / `paid` / `failed`.
- `stripe_transfer_id` (CharField 255, blank), `error_code` (CharField 100,
  blank).
- `attempt` (PositiveInteger, default 0) - part of the transfer idempotency key.
- `created`, `updated`; unique `(order, seller)`.
- `gross_dollars`, `fee_dollars`, `amount_dollars` properties.

> **Locked shapes:** `Item.is_sold` and `Order.paid` are written only by the
> Stripe webhook; `SellerAccount.transfers_active` gates purchase;
> `SellerPayout(order, seller)` and `Review(order, seller)` are unique. Do not
> re-derive sold/paid state elsewhere.

## Tech stack

- **Django 5.1 / Python 3.12** - web framework and ORM.
- **PostgreSQL / SQLite** - production database / local development.
- **Redis** - cache backend and Channels layer.
- **Django Channels + Daphne** - ASGI server and WebSocket chat.
- **Celery + RabbitMQ** - async order-confirmation email; future notification
  jobs.
- **Stripe** - Checkout Sessions, webhooks, Connect Express, and transfers.
- **Django templates + Tailwind CSS v4** - compiled design-token build;
  Instrument Serif + Inter; no runtime CDN.
- **uWSGI + Daphne + Nginx** - HTTP and ASGI serving.
- **Docker Compose** - `db`, `cache`, `web`, `daphne`, `nginx`, `rabbitmq`,
  `celery`, and `stripe-cli`.

## Monetization

Transaction-fee marketplace: Passage keeps **10%** of each seller's item
subtotal; the rest is transferred to the seller's connected Stripe account.
`PLATFORM_FEE_PERCENT = 10` is the single constant. Stripe processing fees are
paid from the platform balance. Checkout collects once per order; the webhook
creates one `SellerPayout` and one transfer per seller.

## UI/UX

Editorial-warm: paper/off-white surfaces, near-black ink, deep forest green, and
a coral accent; Instrument Serif display + Inter UI; image-first cards, thin
rules, and restrained shadows; responsive from 375px; keyboard accessible; AA
contrast.

Routes:

- `/` - home/landing.
- `/signup/`, `/login/`, `/logout/`, `/contact/`.
- `/items/` - browse, search, category filter; `/items/new/`, `/items/<id>/`,
  `/items/<id>/edit/`, `/items/<id>/delete/`.
- `/dashboard/` - seller listings; `/dashboard/sold/` - sold items and payout
  status.
- `/cart/`, `/cart/add/<item_id>/`, `/cart/remove/<item_id>/`.
- `/orders/create/`, `/orders/history/`.
- `/payment/process/`, `/payment/completed/`, `/payment/canceled/`,
  `/payment/webhook/`, `/payment/connect/` (+ refresh/return/dashboard),
  `/payment/webhook/connect/`.
- `/inbox/`, `/inbox/<id>/`, `/inbox/new/<item_id>/`.
- `/reviews/item/<item_pk>/new/`.
- `/favorites/`, `/favorites/item/<item_pk>/toggle/`.
- `/notifications/`, `/notifications/<id>/open/`,
  `/notifications/read-all/`.
- `/admin/` - Django admin.

## Deployment

Self-hosted via Docker Compose today: Postgres, Redis, RabbitMQ, uWSGI web,
Daphne ASGI, Nginx, Celery, and a local `stripe-cli` forwarder. `prod.py`
currently allows `alizon.com`; the Passage target is `passagemarket.com`, and the
rename will update `prod.py`, Nginx, and the TLS filenames.

> TODO: no managed host chosen. A container-native host fits the multi-service
> stack better than a serverless target. `SECRET_KEY`/`DEBUG` hardening and
> env-var wiring are build-plan item 16. Stripe and database configuration are
> read from `.env` via `python-decouple`.

## Open questions

- **Brand vs code:** Passage is the planned brand, but the current templates,
  email from-address, Celery app name, `prod.py`, Nginx, and TLS filenames still
  say AliZon. Feature 17a closes this.
- **Money type:** `Item.price` is a `FloatField`, while `OrderItem.price` and
  payout amounts are exact decimals/cents. If exact money handling matters,
  migrate `Item.price` to `DecimalField` in a later data pass.
- **Local pickup:** no location/pickup field; adding one is a scope change, not
  a UI pass.
- **Managed hosting:** not chosen; see build-plan item 16.
- **Secrets:** `SECRET_KEY` is still hardcoded in `settings/base.py` and `DEBUG`
  defaults to `True`; item 16 owns the hardening.
