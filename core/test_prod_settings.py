"""
Production settings refuse a guessable SECRET_KEY and pass Django's deployment checklist.

djangoerp.settings picks dev or prod once, at import, so each case runs in a subprocess with
DJANGO_SETTINGS_MODULE=djangoerp.settings.prod. Every variable the outcome depends on is set explicitly, because
settings also read the repo's .env for any variable the environment leaves unset.
"""

import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parent.parent

REFUSED = "ImproperlyConfigured: SECRET_KEY is empty or a 'django-insecure' placeholder"

# Loads settings with read_env stubbed out, so a developer's .env cannot supply a key the case leaves unset.
SETUP_WITHOUT_DOTENV = 'import environ; environ.Env.read_env = lambda *a, **k: None; import django; django.setup()'


def run_prod(args, **env):
    """Run `python <args>` in the repo root under prod settings; SECRET_KEY is unset unless `env` sets it."""
    environment = {key: value for key, value in os.environ.items() if key != 'SECRET_KEY'}
    environment |= {
        'DJANGO_SETTINGS_MODULE': 'djangoerp.settings.prod',
        'DATABASE_URL': 'sqlite:///:memory:',
        'ALLOWED_HOSTS': 'erp.example.com',
        'SECURE_SSL_REDIRECT': 'True',
        **env,
    }
    return subprocess.run(
        [sys.executable, *args], cwd=ROOT, env=environment, capture_output=True, text=True, timeout=120
    )


class ProdSettingsTests(SimpleTestCase):
    def test_an_unset_secret_key_is_refused(self):
        result = run_prod(['-c', SETUP_WITHOUT_DOTENV])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('ImproperlyConfigured: Set the SECRET_KEY environment variable', result.stderr)

    def test_an_empty_or_placeholder_secret_key_is_refused(self):
        for key in ('', '   ', 'django-insecure-change-me', 'django-insecure-x'):
            with self.subTest(key=key):
                result = run_prod(['manage.py', 'check'], SECRET_KEY=key)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(REFUSED, result.stderr)

    def test_a_strong_key_passes_check_deploy_with_no_warnings(self):
        command = ['manage.py', 'check', '--deploy', '--fail-level', 'WARNING']
        result = run_prod(command, SECRET_KEY=secrets.token_urlsafe(50))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('System check identified no issues', result.stdout)


# Prints the production values these tests pin, as JSON, from a fresh interpreter under prod settings.
SHOW_PROD_VALUES = (
    SETUP_WITHOUT_DOTENV + '; import json; from django.conf import settings as s; '
    'print(json.dumps({'
    '"rates": s.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"], '
    '"num_proxies": s.REST_FRAMEWORK["NUM_PROXIES"], '
    '"proxy_ssl_header": getattr(s, "SECURE_PROXY_SSL_HEADER", None), '
    '"conn_max_age": s.DATABASES["default"]["CONN_MAX_AGE"], '
    '"conn_health_checks": s.DATABASES["default"]["CONN_HEALTH_CHECKS"], '
    '"formatter": s.LOGGING["handlers"]["stdout"]["formatter"], '
    '"cache": s.CACHES["default"]["BACKEND"]}))'
)


# The variables the baseline reads. Each case starts with all of them unset, so the prod defaults apply unless it
# sets one.
BASELINE_VARIABLES = (
    'TRUSTED_PROXY_COUNT', 'LOG_FORMAT', 'CACHE_URL', 'DB_CONN_MAX_AGE',
    'API_THROTTLE_ANON', 'API_THROTTLE_USER', 'API_THROTTLE_AUTH',
)


class ProdBaselineTests(SimpleTestCase):
    """The production baseline: rate limits, connection reuse, JSON logs, and no forwarding header trusted unasked."""

    def prod_values(self, **env):
        environment = {k: v for k, v in os.environ.items() if k != 'SECRET_KEY' and k not in BASELINE_VARIABLES}
        environment |= {
            'DJANGO_SETTINGS_MODULE': 'djangoerp.settings.prod',
            'DATABASE_URL': 'sqlite:///:memory:',
            'ALLOWED_HOSTS': 'erp.example.com',
            'SECRET_KEY': secrets.token_urlsafe(50),
            **env,
        }
        result = subprocess.run(
            [sys.executable, '-c', SHOW_PROD_VALUES], cwd=ROOT, env=environment, capture_output=True, text=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout.strip().splitlines()[-1])

    def test_production_turns_rate_limits_on_and_reuses_connections(self):
        values = self.prod_values()
        self.assertEqual(values['rates'], {'anon': '60/minute', 'user': '1200/minute', 'auth': '20/minute'})
        self.assertEqual(values['conn_max_age'], 60)
        self.assertIs(values['conn_health_checks'], True)
        self.assertEqual(values['formatter'], 'json')

    def test_no_forwarding_header_is_trusted_by_default(self):
        values = self.prod_values()
        self.assertEqual(values['num_proxies'], 0)
        self.assertIsNone(values['proxy_ssl_header'])

    def test_a_declared_proxy_is_trusted_for_https_and_the_client_address(self):
        values = self.prod_values(TRUSTED_PROXY_COUNT='1')
        self.assertEqual(values['num_proxies'], 1)
        self.assertEqual(values['proxy_ssl_header'], ['HTTP_X_FORWARDED_PROTO', 'https'])

    def test_rates_connection_age_log_format_and_cache_follow_the_environment(self):
        values = self.prod_values(
            API_THROTTLE_AUTH='5/minute', DB_CONN_MAX_AGE='0', LOG_FORMAT='text', CACHE_URL='redis://cache:6379/1'
        )
        self.assertEqual(values['rates']['auth'], '5/minute')
        self.assertEqual(values['conn_max_age'], 0)
        self.assertEqual(values['formatter'], 'text')
        self.assertEqual(values['cache'], 'django.core.cache.backends.redis.RedisCache')
