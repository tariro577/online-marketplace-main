import os

# base.py reads these with no default; fake values let the suite run with no .env
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("STRIPE_PUBLISHABLE_KEY", "pk_test_fake")
os.environ.setdefault("STRIPE_SECRET_KEY", "sk_test_fake")
os.environ.setdefault("STRIPE_WEBHOOK_SECRET", "whsec_test_fake")
os.environ.setdefault("STRIPE_CONNECT_WEBHOOK_SECRET", "whsec_test_connect_fake")

from .base import *

# fixed fakes so a real key in the shell can never reach a test
STRIPE_PUBLISHABLE_KEY = "pk_test_fake"
STRIPE_SECRET_KEY = "sk_test_fake"
STRIPE_WEBHOOK_SECRET = "whsec_test_fake"
STRIPE_CONNECT_WEBHOOK_SECRET = "whsec_test_connect_fake"

# the test runner swaps this for an in-memory database
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}

# safety net: an unpatched .delay runs inline instead of opening a broker connection
CELERY_TASK_ALWAYS_EAGER = True

# speed only
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
