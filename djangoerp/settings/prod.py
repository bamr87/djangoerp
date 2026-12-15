from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403,F405

DEBUG = False

# No default: base.py's fallback is a public 'django-insecure-' key, and SECRET_KEY signs sessions, password-reset
# links and every JWT (SimpleJWT's SIGNING_KEY defaults to it). An unset variable already raises
# ImproperlyConfigured (django-environ); an empty one or a 'django-insecure' placeholder raises here, so production
# never starts on a guessable key. No length rule: the Dockerfile's prod stage runs collectstatic with a throwaway
# SECRET_KEY=build-time-only.
SECRET_KEY = env('SECRET_KEY')  # noqa: F405
if not SECRET_KEY.strip() or SECRET_KEY.lstrip().startswith('django-insecure'):
    raise ImproperlyConfigured(
        "SECRET_KEY is empty or a 'django-insecure' placeholder; production needs a strong private key. "
        'Generate one with: python3 -c "import secrets; print(secrets.token_urlsafe(50))"'
    )

# Enforce these in production via environment
SECURE_HSTS_SECONDS = 31536000
SECURE_SSL_REDIRECT = env.bool('SECURE_SSL_REDIRECT', default=True)  # noqa: F405
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Rate limits (base.py explains the scopes). These defaults suit a company's own staff and integrations on one
# deployment; raise them for heavy API clients rather than switching a scope off.
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'] = {  # noqa: F405
    'anon': env('API_THROTTLE_ANON', default='60/minute'),  # noqa: F405
    'user': env('API_THROTTLE_USER', default='1200/minute'),  # noqa: F405
    'auth': env('API_THROTTLE_AUTH', default='20/minute'),  # noqa: F405
}

# Reuse a database connection for this many seconds instead of opening one per request, and check it before reuse so
# a connection the server dropped is replaced rather than failing the request. 0 opens one per request.
DATABASES['default']['CONN_MAX_AGE'] = env.int('DB_CONN_MAX_AGE', default=60)  # noqa: F405
DATABASES['default']['CONN_HEALTH_CHECKS'] = True  # noqa: F405

# One JSON object per line unless LOG_FORMAT says otherwise; base.py built the handler before this default applied.
LOG_FORMAT = env('LOG_FORMAT', default='json')  # noqa: F405
LOGGING['handlers']['stdout']['formatter'] = 'json' if LOG_FORMAT == 'json' else 'text'  # noqa: F405
