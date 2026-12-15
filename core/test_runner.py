"""
The project's test runner: Django's own, with the console log handler quiet unless asked.

``LOGGING`` sends everything to stdout in every environment, so ``manage.py test`` would otherwise print each 4xx the
suite provokes on purpose. The handler is raised to ``TEST_LOG_LEVEL`` (default ``CRITICAL``) for the run; set
``TEST_LOG_LEVEL=INFO`` to see the logs. pytest captures output itself and shows it only for a failing test, so it does
not use this runner.
"""

import logging
import os

from django.conf import settings
from django.test.runner import DiscoverRunner


class QuietLogsRunner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        level = os.environ.get('TEST_LOG_LEVEL', 'CRITICAL').upper()
        # The configured handler now, and the configuration itself: a test that calls django.setup() again (the route
        # reference test runs tools/gen_api_routes.py in-process) rebuilds the handler from settings.LOGGING.
        handler_config = settings.LOGGING['handlers']['stdout']
        self._configured_level = handler_config.get('level')
        handler_config['level'] = level
        for handler in logging.getLogger().handlers:
            if getattr(handler, 'name', None) == 'stdout':
                handler.setLevel(level)

    def teardown_test_environment(self, **kwargs):
        handler_config = settings.LOGGING['handlers']['stdout']
        if self._configured_level is None:
            handler_config.pop('level', None)
        else:
            handler_config['level'] = self._configured_level
        for handler in logging.getLogger().handlers:
            if getattr(handler, 'name', None) == 'stdout':
                handler.setLevel(self._configured_level or logging.NOTSET)
        super().teardown_test_environment(**kwargs)
