"""
Structured logs for production: one JSON object per line on stdout, each carrying the request's id.

``RequestIdMiddleware`` stores the id it echoes in ``X-Request-Id`` in ``request_id_var`` for the life of the request,
so a log line written anywhere while serving it (a view, a service, Django's own ``django.request`` error log) can be
matched to the response a client reports. Outside a request the id is ``None``.

``LOGGING`` in ``djangoerp/settings/base.py`` attaches ``RequestIdFilter`` to the console handler and picks
``JsonFormatter`` or a plain-text format from ``LOG_FORMAT``; production defaults to JSON.
"""

import json
import logging
from contextvars import ContextVar
from datetime import datetime, timezone

request_id_var = ContextVar('request_id', default=None)

# Attributes every LogRecord has; anything else on a record came from `extra=` and is copied into the JSON object.
_RECORD_ATTRIBUTES = frozenset(vars(logging.LogRecord('', 0, '', 0, '', (), None))) | {'message', 'asctime'}


class RequestIdFilter(logging.Filter):
    """
    Stamp ``record.request_id`` from the current request, or ``None`` outside one.

    Django logs a 4xx response (``django.request``) after the middleware chain has returned, when ``request_id_var``
    is already reset; those records carry the request itself, so its ``request_id`` is used instead.
    """

    def filter(self, record):
        record.request_id = request_id_var.get() or getattr(getattr(record, 'request', None), 'request_id', None)
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per record: time (UTC, ISO 8601), level, logger, message, request id, extras, traceback."""

    def format(self, record):
        payload = {
            'time': datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(timespec='milliseconds'),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'request_id': getattr(record, 'request_id', None),
        }
        request = getattr(record, 'request', None)
        if request is not None:
            # Django's request logs pass the request object; its repr would include the query string, which can carry
            # tokens, so only the method and path are written.
            payload['method'] = getattr(request, 'method', None)
            payload['path'] = getattr(request, 'path', None)
        for key, value in vars(record).items():
            if key not in _RECORD_ATTRIBUTES and key not in payload and key != 'request':
                payload[key] = value
        if record.exc_info:
            payload['exc_info'] = self.formatException(record.exc_info)
        if record.stack_info:
            payload['stack_info'] = self.formatStack(record.stack_info)
        return json.dumps(payload, default=str)
