import os
from datetime import timedelta
from pathlib import Path

import environ

env = environ.Env()

BASE_DIR = Path(__file__).resolve().parent.parent.parent

environ.Env.read_env(os.path.join(BASE_DIR, '.env'), overwrite=False)

# A development and test fallback only: settings/prod.py reads SECRET_KEY with no default and refuses this value.
SECRET_KEY = env('SECRET_KEY', default='django-insecure-change-me')

DEBUG = False

ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])

# Origins allowed to send unsafe requests (forms, the admin) when they differ from the request's own host, for example
# an admin reached through a separate HTTPS hostname. Full origins: https://erp.example.com.
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])

# How many reverse proxies (a load balancer, nginx, a platform router) sit in front of the app and append to
# X-Forwarded-For. 0, the default, trusts no forwarding header: the client address is REMOTE_ADDR and HTTPS is what the
# connection itself says. Set it to the real count behind a TLS-terminating proxy, and only then: a header the app
# trusts but no proxy overwrites is one any client can forge, which would let it dodge per-client rate limits.
TRUSTED_PROXY_COUNT = env.int('TRUSTED_PROXY_COUNT', default=0)
if TRUSTED_PROXY_COUNT:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third-party
    'rest_framework',
    'rest_framework_simplejwt',
    'django_filters',
    'corsheaders',
    'drf_yasg',
    # Local — financial core
    'core',
    'company',
    'accounts',
    'coa',
    'journal',
    'invoices',
    'reports',
    # Local — supply chain, manufacturing, planning
    'partners',
    'products',
    'inventory',
    'purchasing',
    'sales',
    'manufacturing',
    'mrp',
    # Local — agent simulation sandbox and console
    'simulation',
    # Local — the workspace: the common app shell over every module's API
    'workspace',
]

MIDDLEWARE = [
    # First, so its X-Request-Id / X-App-Version reach every response, redirects and static files included.
    'core.middleware.RequestIdMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# Served by /health/ and /version. release-please rewrites it in each release PR (release-please-config.json
# extra-files), so the running version cannot drift from the release tag.
APP_VERSION = '0.6.0'  # x-release-please-version

# Build identity for /version (UPS-BE-11). The prod image build sets both (Dockerfile build args); when they are
# unset, /version reports null rather than a guess.
GIT_SHA = env.str('GIT_SHA', default='') or None
BUILT_AT = env.str('BUILT_AT', default='') or None

# The fleet "Improve this page" widget (templates/includes/fleet-feedback.html) files issues against this repo and
# branch; company.context_processors.fleet hands both, with APP_VERSION, to every template. The fleet assistant
# panel (templates/includes/fleet-assist.html) reads the same three and is on only under DEBUG.
FLEET_REPO = 'bash-365/djangoerp'
FLEET_BRANCH = env('FLEET_BRANCH', default='main')

ROOT_URLCONF = 'djangoerp.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'company.context_processors.fleet',
                'workspace.context_processors.navigation',
            ],
        },
    },
]

WSGI_APPLICATION = 'djangoerp.wsgi.application'

DATABASES = {
    'default': env.db('DATABASE_URL', default='sqlite:///db.sqlite3')
}

# Per-process memory unless CACHE_URL names a shared cache. Production should share one (redis://host:6379/1): rate
# limits count requests in the cache, and with a per-process cache each worker keeps its own count.
CACHES = {
    'default': env.cache('CACHE_URL', default='locmemcache://'),
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
# public/ holds the fleet kits' scripts: the hub's `tools/fanout.sh --kit feedback` and `--kit assist` vendor them
# there and upgrade them in place, so they stay put. The 'js' prefix serves them where the kits' Django includes ask
# for them: static/js/fleet-feedback.js, static/js/fleet-feedback-capture.js and static/js/fleet-assist.js.
STATICFILES_DIRS = [('js', BASE_DIR / 'public')]

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# REST Framework
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    # DRF's handler plus a 409 for a delete a PROTECT/RESTRICT foreign key refuses (else a 500).
    'EXCEPTION_HANDLER': 'core.exceptions.exception_handler',
    # Rate limits, answered with 429 and Retry-After. Anonymous requests count per client address, signed-in ones per
    # user, and sign-in and token refresh (scope `auth`, accounts/views.py) per address on their own budget. A rate of
    # None switches a scope off: that is the default here, so development and the test suite run unthrottled, and
    # settings/prod.py sets real rates. Each variable takes DRF's `<n>/<second|minute|hour|day>`.
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': env('API_THROTTLE_ANON', default=None),
        'user': env('API_THROTTLE_USER', default=None),
        'auth': env('API_THROTTLE_AUTH', default=None),
    },
    # The client address rate limits key on. DRF's own default (None) takes the whole X-Forwarded-For header, which
    # the client controls; pinning it to TRUSTED_PROXY_COUNT reads REMOTE_ADDR, or the address the nearest trusted
    # proxy recorded.
    'NUM_PROXIES': TRUSTED_PROXY_COUNT,
}

# JWT
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=env.int('JWT_ACCESS_TOKEN_LIFETIME_MINUTES', default=60)),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=env.int('JWT_REFRESH_TOKEN_LIFETIME_DAYS', default=7)),
    'ROTATE_REFRESH_TOKENS': False,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_HEADER_NAME': 'HTTP_AUTHORIZATION',
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

# Swagger
SWAGGER_SETTINGS = {
    'SECURITY_DEFINITIONS': {
        'Bearer': {
            'type': 'apiKey',
            'name': 'Authorization',
            'in': 'header',
            'description': 'JWT auth. Use: Bearer <access-token>',
        }
    },
    # /swagger/#/<tag> opens that tag's section; the landing page links each /api/<area>/ prefix there
    # (company.views.API_AREAS).
    'DEEP_LINKING': True,
}

# Logging. Everything goes to stdout, where a container platform or systemd collects it, at LOG_LEVEL. LOG_FORMAT
# `json` writes one object per line (core.logging.JsonFormatter), `text` a readable line; settings/prod.py defaults to
# json. Both carry the request's X-Request-Id. Django's default configuration printed nothing at all once DEBUG was off
# and ADMINS was empty, so a 500's traceback was lost; django.request errors now reach the same handler.
LOG_LEVEL = env('LOG_LEVEL', default='INFO').upper()
LOG_FORMAT = env('LOG_FORMAT', default='text')
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'filters': {
        'request_id': {'()': 'core.logging.RequestIdFilter'},
    },
    'formatters': {
        'json': {'()': 'core.logging.JsonFormatter'},
        'text': {'format': '%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s'},
    },
    'handlers': {
        'stdout': {
            'class': 'logging.StreamHandler',
            'stream': 'ext://sys.stdout',
            'filters': ['request_id'],
            'formatter': 'json' if LOG_FORMAT == 'json' else 'text',
        },
    },
    'root': {'handlers': ['stdout'], 'level': LOG_LEVEL},
    'loggers': {
        # Django's own loggers propagate to root; django.server (runserver's access lines) keeps its own handler.
        'django': {'level': LOG_LEVEL},
        # One line per query at DEBUG would drown everything else; raise it explicitly to see SQL.
        'django.db.backends': {'level': env('LOG_LEVEL_SQL', default='INFO').upper()},
    },
}

# `manage.py test` keeps the console quiet unless TEST_LOG_LEVEL asks for logs (core/test_runner.py).
TEST_RUNNER = 'core.test_runner.QuietLogsRunner'

# Celery
CELERY_BROKER_URL = env('REDIS_URL', default='redis://localhost:6379/0')
CELERY_RESULT_BACKEND = env('REDIS_URL', default='redis://localhost:6379/0')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ALWAYS_EAGER = env.bool('CELERY_TASK_ALWAYS_EAGER', default=False)
CELERY_TASK_EAGER_PROPAGATES = env.bool('CELERY_TASK_EAGER_PROPAGATES', default=False)

# Agent simulation sandbox (simulation/). Agents post real documents and journal entries, so they only run on a
# database flagged as a sandbox; prod leaves this off, dev turns it on (settings/dev.py).
SIMULATION_SANDBOX = env.bool('SIMULATION_SANDBOX', default=False)
# The small model the "llm" driver gives each reviewing agent; needs ANTHROPIC_API_KEY (or an `ant auth login`
# profile). Without credentials every review falls back to the heuristic policy and says so.
SIMULATION_AGENT_MODEL = env('SIMULATION_AGENT_MODEL', default='claude-haiku-5-5')
SIMULATION_LLM_TIMEOUT = env.float('SIMULATION_LLM_TIMEOUT', default=30.0)

# CORS
CORS_ALLOWED_ORIGINS = env.list(
    'CORS_ALLOWED_ORIGINS',
    default=['http://localhost:3000', 'http://127.0.0.1:3000'],
)
