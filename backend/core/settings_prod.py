"""
Production Django Settings for Jadeed Al Jazeera Egg Trading LLC CRM.

Enforces:
  - DEBUG = False
  - Mandatory HTTPS / SSL redirection
  - Secure HttpOnly and SameSite cookie flags
  - Strict HSTS headers (1 year, subdomains, preload)
  - PostgreSQL with connection pooling
  - Restricted CORS and CSRF trusted origins
"""

import os
from .settings import *

# 1. Enforce Non-Debug in Production
DEBUG = False

# 2. Secret Key Validation
SECRET_KEY = os.environ["SECRET_KEY"]
if len(SECRET_KEY) < 50 or "insecure" in SECRET_KEY.lower():
    raise ValueError("Production SECRET_KEY must be a cryptographically strong secret at least 50 chars long.")

# 3. Allowed Hosts
_hosts = os.environ.get("ALLOWED_HOSTS", "")
if not _hosts:
    raise ValueError("ALLOWED_HOSTS environment variable must be specified for production.")
ALLOWED_HOSTS = [h.strip() for h in _hosts.split(",") if h.strip()]

# 4. Mandatory PostgreSQL Database (configurable via environment)
DB_ENGINE = os.environ.get("DB_ENGINE", "django.db.backends.postgresql")
DATABASES = {
    "default": {
        "ENGINE": DB_ENGINE,
        "NAME": os.environ.get("DB_NAME", "jadeed_crm_prod"),
        "USER": os.environ.get("DB_USER", "jadeed_db_user"),
        "PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "HOST": os.environ.get("DB_HOST", "localhost"),
        "PORT": os.environ.get("DB_PORT", "5432"),
        "CONN_MAX_AGE": int(os.environ.get("CONN_MAX_AGE", "600")),
        "OPTIONS": {
            "connect_timeout": 10,
            "sslmode": os.environ.get("DB_SSLMODE", "prefer"),
        } if "postgresql" in DB_ENGINE else {},
    }
}

# 5. Security & HTTPS Hardening
SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "True").lower() == "true"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = False  # Allows JS to read for API X-CSRFToken headers
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# HTTP Strict Transport Security (HSTS)
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "31536000"))  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Browser Protection Headers
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# 6. CORS & CSRF Trusted Origins
_cors_origins = os.environ.get("CORS_ALLOWED_ORIGINS", "")
CORS_ALLOWED_ORIGINS = [o.strip() for o in _cors_origins.split(",") if o.strip()]
CORS_ALLOW_CREDENTIALS = True

_csrf_origins = os.environ.get("CSRF_TRUSTED_ORIGINS", "")
CSRF_TRUSTED_ORIGINS = [o.strip() for o in _csrf_origins.split(",") if o.strip()]

# 7. Static & Media Storage
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"

# 8. Production Logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name}:{lineno} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": os.environ.get("LOG_LEVEL", "INFO"),
    },
    "loggers": {
        "django.security": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "api": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": True,
        },
    },
}
