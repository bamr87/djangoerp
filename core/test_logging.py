"""
Structured logging: every line carries the request's id, JSON lines parse, and a 500 is never silent.

Before this, Django's default configuration printed nothing once DEBUG was off and ADMINS was empty, so a production
500 left no traceback anywhere. These tests pin that it now reaches the stdout handler, with the X-Request-Id the
client saw.
"""

import io
import json
import logging
import sys

from django.http import HttpResponse
from django.test import Client, RequestFactory, SimpleTestCase, override_settings
from django.urls import path

from core.logging import JsonFormatter, RequestIdFilter, request_id_var
from core.middleware import RequestIdMiddleware


def boom(request):
    raise RuntimeError('the ledger caught fire')


def ok(request):
    logging.getLogger('djangoerp.test').info('inside the view')
    return HttpResponse('ok')


urlpatterns = [path('boom/', boom), path('ok/', ok)]


def make_record(message='hello', **extra):
    record = logging.LogRecord('djangoerp.test', logging.INFO, __file__, 1, message, (), None)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


class JsonFormatterTests(SimpleTestCase):
    def test_a_record_is_one_json_object_with_the_core_fields(self):
        record = make_record('posted %s', request_id='abc123')
        record.args = ('JE-0001',)
        payload = json.loads(JsonFormatter().format(record))
        self.assertEqual(payload['message'], 'posted JE-0001')
        self.assertEqual(payload['level'], 'INFO')
        self.assertEqual(payload['logger'], 'djangoerp.test')
        self.assertEqual(payload['request_id'], 'abc123')
        self.assertRegex(payload['time'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}\+00:00$')

    def test_extras_are_kept_and_values_json_cannot_encode_become_strings(self):
        from decimal import Decimal

        payload = json.loads(JsonFormatter().format(make_record(entry='JE-7', amount=Decimal('10.50'))))
        self.assertEqual(payload['entry'], 'JE-7')
        self.assertEqual(payload['amount'], '10.50')

    def test_a_traceback_is_included(self):
        try:
            raise ValueError('unbalanced')
        except ValueError:
            record = logging.LogRecord('djangoerp.test', logging.ERROR, __file__, 1, 'failed', (), sys.exc_info())
        payload = json.loads(JsonFormatter().format(record))
        self.assertIn('ValueError: unbalanced', payload['exc_info'])


class RequestIdPropagationTests(SimpleTestCase):
    def test_the_middleware_exposes_the_id_while_serving_and_clears_it_after(self):
        seen = {}

        def view(request):
            seen['id'] = request_id_var.get()
            return HttpResponse('ok')

        response = RequestIdMiddleware(view)(RequestFactory().get('/', HTTP_X_REQUEST_ID='trace-42'))
        self.assertEqual(seen['id'], 'trace-42')
        self.assertEqual(response['X-Request-Id'], 'trace-42')
        self.assertIsNone(request_id_var.get())

    def test_the_filter_stamps_the_current_id_or_none(self):
        record = make_record()
        RequestIdFilter().filter(record)
        self.assertIsNone(record.request_id)
        token = request_id_var.set('trace-7')
        try:
            RequestIdFilter().filter(record)
        finally:
            request_id_var.reset(token)
        self.assertEqual(record.request_id, 'trace-7')


@override_settings(ROOT_URLCONF=__name__, DEBUG=False)
class LogOutputTests(SimpleTestCase):
    """What actually reaches the configured stdout handler (settings.LOGGING), captured by swapping its stream."""

    def capture(self, formatter=None):
        handler = next(h for h in logging.getLogger().handlers if getattr(h, 'name', None) == 'stdout')
        buffer = io.StringIO()
        old_stream = handler.setStream(buffer)
        old_formatter, old_level = handler.formatter, handler.level
        handler.setLevel(logging.NOTSET)  # the test runner quiets it (core/test_runner.py)
        if formatter is not None:
            handler.setFormatter(formatter)

        def restore():
            handler.setStream(old_stream)
            handler.setFormatter(old_formatter)
            handler.setLevel(old_level)

        self.addCleanup(restore)
        return buffer

    def test_a_500_is_logged_with_its_traceback_and_request_id(self):
        buffer = self.capture(JsonFormatter())
        response = Client(raise_request_exception=False).get('/boom/', HTTP_X_REQUEST_ID='trace-500')
        self.assertEqual(response.status_code, 500)
        lines = [json.loads(line) for line in buffer.getvalue().splitlines()]
        errors = [line for line in lines if line['logger'] == 'django.request' and line['level'] == 'ERROR']
        self.assertEqual(len(errors), 1, lines)
        self.assertEqual(errors[0]['request_id'], 'trace-500')
        self.assertIn('RuntimeError: the ledger caught fire', errors[0]['exc_info'])

    def test_a_4xx_logged_after_the_middleware_returns_still_carries_the_id_but_not_the_query_string(self):
        buffer = self.capture(JsonFormatter())
        Client().get('/missing/?token=s3cret', HTTP_X_REQUEST_ID='trace-404')
        lines = [json.loads(line) for line in buffer.getvalue().splitlines()]
        warnings = [line for line in lines if line['logger'] == 'django.request']
        self.assertEqual(len(warnings), 1, lines)
        self.assertEqual(warnings[0]['request_id'], 'trace-404')
        line = warnings[0]
        self.assertEqual((line['method'], line['path'], line['status_code']), ('GET', '/missing/', 404))
        self.assertNotIn('s3cret', buffer.getvalue())

    def test_application_logs_inside_a_request_carry_its_id(self):
        buffer = self.capture(JsonFormatter())
        Client().get('/ok/', HTTP_X_REQUEST_ID='trace-ok')
        lines = [json.loads(line) for line in buffer.getvalue().splitlines()]
        mine = [line for line in lines if line['logger'] == 'djangoerp.test']
        self.assertEqual([(line['message'], line['request_id']) for line in mine], [('inside the view', 'trace-ok')])
