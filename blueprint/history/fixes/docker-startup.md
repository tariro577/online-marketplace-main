# Fix: Docker Compose won't start

**Type:** Fix
**Status:** verified
**Branch:** fix/docker-startup

## The problem

`docker-compose up --build` didn't work. Reproduced and isolated three
compounding issues, in the order a fresh run hits them:

1. No `.env` file existed anywhere in the repo, and no `.env.example`
   documented what it needed. `stripe-cli`'s `env_file: .env` reference made
   `docker compose` refuse to start at all (`docker compose config` failed
   outright).
2. Even with `.env` created, `settings/base.py` reads
   `STRIPE_PUBLISHABLE_KEY`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, and
   a hardcoded `SECRET_KEY` via `python-decouple` with no defaults - `web`,
   `daphne`, and `celery` would crash on Django startup without them.
3. `Puddle/ssl/alizon.key` (a private key) was committed to git, and the
   README's own setup steps were wrong: `http://127.0.0.1/` when Nginx
   force-redirects to HTTPS, and `python manage.py migrate` from the wrong
   working directory (`manage.py` lives in `Puddle/`, not the repo root).
4. Found only by actually running the stack after the above were fixed:
   `item.views.items` (the `/items/` browse page) 500'd for every anonymous
   visitor - `.exclude(created_by=request.user)` raised a `TypeError` because
   `AnonymousUser` isn't a real `User` row.

## The fix

- Add `.env.example` documenting every required variable.
- Move `SECRET_KEY` out of `settings/base.py` into `.env`
  (`config("SECRET_KEY")`, no hardcoded fallback).
- Untrack `Puddle/ssl/alizon.key`, gitignore it going forward, and regenerate
  a fresh self-signed key/cert pair (also covering `localhost`/`127.0.0.1` as
  SANs, which the old cert didn't).
- Fix the README's Docker and local-dev steps: `.env` and cert-generation
  steps, `https://127.0.0.1/`, and the correct `manage.py` working directory.
- Guard `item.views.items`'s exclude behind `request.user.is_authenticated`.

## Build steps

1. Apply all of the above in one pass (root cause and fix are tightly coupled
   across `.env.example`, `settings/base.py`, `.gitignore`, the SSL files,
   `README.md`, and `item/views.py`).
   **Done when:** `docker compose up --build` brings up all seven services
   clean, migrations apply, and `/`, `/items/`, `/login/`, `/signup/`, and
   `/contact/` all return 200 for an anonymous visitor.

## Verify

Ran the full stack with `docker compose up --build` end to end:

- All services (`db`, `cache`, `rabbitmq`, `web`, `daphne`, `celery`, `nginx`)
  started clean - no crashes, no cert errors, no decouple errors.
- `docker compose exec -w /code/Puddle web python manage.py migrate` applied
  cleanly.
- `curl -k https://127.0.0.1/<route>` returned 200 for `/`, `/items/`,
  `/login/`, `/signup/`, `/contact/` as an anonymous visitor (before the
  `item/views.py` fix, `/items/` returned 500 with a `TypeError` traceback
  naming `item.views.items`; confirmed fixed after restarting `web`).
- `stripe-cli` still restart-loops in this environment because it was tested
  with a placeholder Stripe key, not a real one - expected, not a defect.

## Independent review

**Target commit:** 358ceca76c12491aaa84fba4f8479ef9949d7649
**Base commit:** 21f6f3346bdefbba09b20ccf3748f442034af0e3
**Base ref:** main
**Spec hash:** 8290454351f12cca8d51f670ba40f03833fc32eb58972c68e4e9fb3cb431d4c9
**Builder adapter / model:** claude / claude-sonnet-5
**Requested reviewer / model / execution:** claude / claude-sonnet-5 / automatic
**Reviewer adapter / model:** claude / claude-sonnet-5
**Reviewer context:** fresh subagent
**Actual execution:** automatic
**Check result:** not-required
**Reviewed at:** 2026-09-08T09:49:47Z
**Verdict:** passed

### Commands

- `git checkout 358ceca76c12491aaa84fba4f8479ef9949d7649` + `git rev-parse HEAD` + `git merge-base HEAD main`: pass (target and merge-base confirmed exact)
- `shasum -a 256 blueprint/context/current-feature.md`: pass (matches recorded spec hash exactly)
- `git log --oneline` / `git diff --stat` over `21f6f334..358ceca`: pass (confirmed the three-commit shape)
- `git show 403c4e7` full diff review: pass
- `openssl x509 -in Puddle/ssl/alizon.crt -noout -text`: pass (fresh RSA 2048 keypair, not reused; SANs now include `localhost`/`127.0.0.1`)
- `git check-ignore -v Puddle/ssl/alizon.key`: pass (now ignored)
- `find . -iname "*.key"`: pass (no private key file present in the working tree at this commit)
- `git status --porcelain`: pass (clean tree, no stray secrets)
- `grep` for live-looking secret patterns across `.claude`, `.agents`, `blueprint`: pass (no matches beyond documented placeholders)
- `docker compose up --build` / live Stripe/webhook flow: unavailable (no Docker daemon in the isolated review worktree)

### Evidence

- `settings/base.py:29` now reads `SECRET_KEY = config("SECRET_KEY")` with no hardcoded literal and no default, mirroring the existing `STRIPE_*` pattern.
- `.env.example` documents every variable `base.py` requires, placeholders only.
- `Puddle/ssl/alizon.key` fully absent from the working tree and gitignored; `alizon.crt` regenerated as distinct key material with equal strength/validity to what it replaced, plus corrected SANs.
- `item/views.py:19-25`: the anonymous-browse fix conditionally applies `.exclude(created_by=request.user)` only when `request.user.is_authenticated` - the correct, minimal guard, preserving authenticated-user behavior.
- README changes are internally consistent with `docker-compose.yml`'s actual service layout.
- The Blueprint-scaffolding commits (`47ca815`, `358ceca`) touch no `Puddle/` application paths.
- Live Docker verification was not re-run in the isolated review worktree (no daemon available); accepted on the builder's reported evidence.

### Findings

- F-01 (P2, open) - pre-existing cache-invalidation key mismatch in `item/views.py`, found while reviewing the same view this fix touched. Does not block this receipt. Remains in the live findings ledger for a future fix.

### Remaining risk

- Live Docker Compose verification (seven-service startup, anonymous route checks) was not independently re-run in this review; accepted on the builder's reported evidence.
- `python-decouple`'s `.env` auto-discovery inside containers was reasoned about, not executed live, in the review worktree.
- `DEBUG = True` in `settings/base.py` and the superseded key still present in git history at the pre-fix commit are pre-existing, already-accepted trade-offs, out of scope for this fix.
