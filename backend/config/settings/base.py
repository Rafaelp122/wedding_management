"""
Base settings shared across all environments.

Never run this directly. Always use an environment-specific module:
- config.settings.development
- config.settings.production
- config.settings.test
"""

from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import environ


env = environ.Env()

BASE_DIR = Path(__file__).resolve().parent.parent.parent

environ.Env.read_env(BASE_DIR.parent / ".env")

SECRET_KEY = env("SECRET_KEY")

STORAGE_PROVIDER = env("STORAGE_PROVIDER", default="R2")

GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", default="")

ENABLE_DJANGO_ADMIN = env.bool("ENABLE_DJANGO_ADMIN", default=False)
TENANCY_FAIL_CLOSED = env.bool("TENANCY_FAIL_CLOSED", default=True)

INSTALLED_APPS = [
    *(
        [
            "django.contrib.admin",
            "django.contrib.messages",
        ]
        if ENABLE_DJANGO_ADMIN
        else []
    ),
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "django.contrib.sites",
    "ninja",
    "ninja_jwt",
    "ninja_jwt.token_blacklist",
    "ninja_extra",
    "corsheaders",
    "apps.core",
    "apps.tenants",
    "apps.users",
    "apps.clients",
    "apps.weddings",
    "apps.contracts",
    "apps.suppliers",
    "apps.finances",
    "apps.logistics",
    "apps.scheduler",
    "apps.notifications",
    "apps.reporting",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "apps.core.middleware.RequestIDMiddleware",
    "apps.tenants.middleware.TenantContextCleanupMiddleware",
    "apps.tenants.middleware.TenantRLSTransactionMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    *(
        ["django.contrib.messages.middleware.MessageMiddleware"]
        if ENABLE_DJANGO_ADMIN
        else []
    ),
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

AUTH_USER_MODEL = "users.User"
AUTHENTICATION_BACKENDS = ["django.contrib.auth.backends.ModelBackend"]

SITE_ID = 1

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
        ),
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=["http://localhost:5173", "http://localhost:3000"],
)
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    "accept",
    "accept-encoding",
    "authorization",
    "content-type",
    "dnt",
    "origin",
    "user-agent",
    "x-csrftoken",
    "x-requested-with",
    "sentry-trace",
    "baggage",
]

NINJA_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=env.int("ACCESS_TOKEN_LIFETIME_MINUTES", default=15)
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=env.int("REFRESH_TOKEN_LIFETIME_DAYS", default=7)
    ),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "uuid",
    "USER_ID_CLAIM": "user_id",
}

# --- Configurações de Segurança de Autenticação ---
AUTH_LOCKOUT_MAX_ATTEMPTS = 5
AUTH_LOCKOUT_DURATION_SECONDS = 900  # 15 minutos de bloqueio temporário

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True
USE_THOUSAND_SEPARATOR = True
DECIMAL_SEPARATOR = ","
THOUSAND_SEPARATOR = "."

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

NINJA_EXTRA = {
    "THROTTLE_RATES": {
        "auth_register": "5/m",
        "auth_login": "5/m",
        "auth_refresh": "5/m",
        "auth_verify": "5/m",
        "auth_google": "5/m",
        "auth_password_reset_request": "3/m",  # pragma: allowlist secret
        "auth_password_reset_confirm": "5/m",  # pragma: allowlist secret
        "auth_verify_email_token": "5/m",  # pragma: allowlist secret
        "auth_resend_verification": "3/m",  # pragma: allowlist secret
        "auth_logout": "10/m",
    }
}

# --- Tasks Framework (Django 6.0 ImmediateBackend para Cloud Run --min-instances=0) ---
TASKS = {
    "default": {
        "BACKEND": "django.tasks.backends.immediate.ImmediateBackend",
    }
}


REDIS_URL = env("REDIS_URL", default="redis://valkey:6379")


def _build_redis_cache_location(redis_url: str, default_db: int = 1) -> str:
    """Normaliza a URL do Redis garantindo DB padrão sem perder query params."""
    parsed = urlsplit(redis_url)
    path = parsed.path if parsed.path not in {"", "/"} else f"/{default_db}"
    return urlunsplit(
        (parsed.scheme, parsed.netloc, path, parsed.query, parsed.fragment)
    )
