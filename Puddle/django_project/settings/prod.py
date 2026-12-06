from decouple import config
from .base import *

DEBUG = False

ADMINS = [
    ("admin", "admin@admin.com"),
]

ALLOWED_HOSTS = ["alizon.com", "www.alizon.com", "daphne", "127.0.0.1"]

REDIS_URL = "redis://cache:6379"
CACHES["default"]["LOCATION"] = REDIS_URL
CHANNEL_LAYERS["default"]["CONFIG"]["hosts"] = [REDIS_URL]

CELERY_BROKER_URL = "amqp://guest:guest@rabbitmq:5672/"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config("POSTGRES_DB", default="postgres"),
        "USER": config("POSTGRES_USER", default="postgres"),
        "PASSWORD": config("POSTGRES_PASSWORD", default="postgres"),
        "HOST": "db",
        "PORT": 5432,
    }
}

# Security
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
