# Django production settings checklist

Read when editing settings, preparing a deploy, or fixing `check --deploy` warnings.
Values below assume Django 5.2 LTS or 6.x behind a TLS-terminating proxy.

## Read everything from the environment

```python
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes"}

def env_list(name: str) -> list[str]:
    return [v.strip() for v in os.environ.get(name, "").split(",") if v.strip()]

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]          # KeyError at boot is intentional
DEBUG = env_bool("DJANGO_DEBUG")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")   # full origins: https://app.example.com
```

`django-environ` or `pydantic-settings` are fine if the project already uses one. Never
commit a real `SECRET_KEY`; rotate with `SECRET_KEY_FALLBACKS` so existing sessions and
signed tokens survive the change.

## Database

```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["DB_NAME"],
        "USER": os.environ["DB_USER"],
        "PASSWORD": os.environ["DB_PASSWORD"],
        "HOST": os.environ["DB_HOST"],
        "PORT": os.environ.get("DB_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"connect_timeout": 5},
    }
}
```

- `CONN_MAX_AGE` > 0 reuses connections per worker; with many workers, total connections
  = workers x threads x replicas. Put PgBouncer in front if that exceeds the server limit
  (transaction pooling requires `DISABLE_SERVER_SIDE_CURSORS = True`).
- Django 5.1+ supports psycopg 3 connection pools with `"OPTIONS": {"pool": True}`; do
  not combine it with `CONN_MAX_AGE` > 0.
- `ATOMIC_REQUESTS = True` wraps every request in a transaction: simple, but long requests
  hold locks. Prefer explicit `transaction.atomic()` in services for new code.

## HTTPS and cookies (behind a proxy)

```python
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")   # only if the proxy always sets it
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000          # start at 3600 and raise after confirming HTTPS everywhere
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False             # preload is hard to undo; opt in deliberately
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
```

`SECURE_PROXY_SSL_HEADER` set while the proxy does not strip client-supplied
`X-Forwarded-Proto` lets attackers fake HTTPS. Confirm the proxy overwrites it.

HSTS changes are sticky in browsers for `SECURE_HSTS_SECONDS`; confirm with the user
before raising it on a production domain.

Django 6.0 adds built-in Content Security Policy support (`SECURE_CSP` and the CSP
middleware). On 5.2, use `django-csp`.

## Static and media files

```python
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},   # or S3 via django-storages
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
```

Run `python manage.py collectstatic --noinput` in the build step. Manifest storage fails
the build on missing referenced files, which is what you want. `STATICFILES_STORAGE` and
`DEFAULT_FILE_STORAGE` were removed in 5.1; use `STORAGES`.

User uploads (media) never go on the app container's disk in multi-instance deploys.

## Logging

```python
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
    "loggers": {"django.request": {"level": "WARNING"}, "django.db.backends": {"level": "WARNING"}},
}
```

Log to stdout; let the platform ship logs. Add a JSON formatter if the log pipeline
expects JSON. Never log request bodies on auth or payment routes.

## Caches and sessions

- Multi-instance deploys need a shared cache (`django.core.cache.backends.redis.RedisCache`)
  for rate limits, cached sessions and throttles. `LocMemCache` is per process.
- `SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"` balances speed and
  durability.

## Server

- WSGI: `gunicorn config.wsgi --workers <2 x cores + 1> --timeout 30`.
- ASGI (async views, streaming, websockets via Channels): `gunicorn config.asgi -k
  uvicorn_worker.UvicornWorker` or `uvicorn config.asgi:application`. Async views on WSGI
  run without a real event loop benefit.
- Health endpoint that does not touch the DB for liveness; a separate readiness check
  that does.

## Final gate

```bash
DJANGO_SETTINGS_MODULE=config.settings DJANGO_DEBUG=0 python manage.py check --deploy --fail-level WARNING
```

Resolve each warning or document why it does not apply (for example, `security.W004`
HSTS while still rolling out). Deploying to production is a user decision: present the
checklist result and wait for confirmation.
