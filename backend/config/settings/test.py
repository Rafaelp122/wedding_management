"""
Test settings: in-memory SQLite, fast password hashers, disabled zeal.
"""

import os
from pathlib import Path

from .base import *


DEBUG = False
TESTING = True
ALLOWED_HOSTS = ["testserver"]
TENANCY_FAIL_CLOSED = True


ENABLE_ZEAL = False

if os.environ.get("POSTGRES_RLS_TEST_DATABASE_URL"):
    _pg_db_config = env.db("POSTGRES_RLS_TEST_DATABASE_URL")
    _pg_db_config["TEST"] = {"NAME": _pg_db_config["NAME"]}
    DATABASES = {"default": _pg_db_config}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
        }
    }

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
DEFAULT_FROM_EMAIL = "test@wedding.com"

# --- Cache Configuration ---
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "test-cache",
    }
}

# --- Tasks Configuration for Testing (Synchronous In-Memory) ---
TASKS = {
    "default": {
        "BACKEND": "django.tasks.backends.immediate.ImmediateBackend",
    }
}

MEDIA_ROOT = Path("/tmp/test_media")  # noqa: S108
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.InMemoryStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}
