import logging

from tapir.core.log_context.request_log_context_middleware import (
    RequestLogContextMiddleware,
)


class RequestLogContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_context = RequestLogContextMiddleware.context.get()
        return True
