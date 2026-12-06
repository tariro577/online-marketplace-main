# Fix: Payment summary image has empty alt text

**Type:** Fix

**Status:** verified

**Branch:** fix/payment-summary-image-has-empty-alt-text

## The problem

On the payment summary (`payment/templates/payment/process.html:27`), each
product image renders `alt="{{ item.item.name }}"`. The loop variable `item` is
an `OrderItem`, which has a `product` field and no `item` field. Django's
template engine silently resolves the missing attribute to an empty string, so
every product image on that page has `alt=""`. Screen readers skip the image
entirely, and when the image fails to load, nothing names the product.

The neighbouring name cell on line 29 already uses `{{ item.product.name }}`
correctly.

Related cleanup: the previous fix (`96fa5dc`) removed the only `{% static %}`
use from `payment/process.html` and `cart/detail.html`, so both now carry an
unused `{% load static %}` on line 2.

## The fix

- Change the alt on line 27 to `{{ item.product.name }}`.
- Remove the now-unused `{% load static %}` from `payment/process.html` and
  `cart/detail.html`.

Must not break:

- The payment summary and cart pages still render, with images from
  `image_url`.
- The Stripe checkout POST from the payment summary.

## Build steps

- [x] **1. Correct the alt text and drop the unused static loads.**
  - **Done when:**
    - The payment summary renders each product image with `alt` equal to that
      product's name.
    - `grep` finds no `item.item` in `payment/templates/` and no
      `{% load static %}` in either template.
    - The payment summary and cart pages return 200.

## Verify

- `python manage.py check` passes.
- Scratch probe, with Django's test client against a test database: an order
  with one item renders `alt="<product name>"` on `/payment/process/`, and
  `/cart/` returns 200.
- In the browser (Docker stack): add an item to the cart, check out to the
  payment summary, and inspect the product image. Its `alt` is the product
  name.
- No test runner is declared, so there are no committed tests (build-plan
  item 15).
