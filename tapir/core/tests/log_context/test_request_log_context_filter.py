import logging

from tapir.core.log_context.request_log_context_filter import RequestLogContextFilter
from tapir.core.log_context.request_log_context_middleware import (
    RequestLogContextMiddleware,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestRequestLogContextFilter(TapirUnitTest):
    @staticmethod
    def _build_record() -> logging.LogRecord:
        return logging.LogRecord(
            name="test",
            level=logging.WARNING,
            pathname="",
            lineno=0,
            msg="message",
            args=None,
            exc_info=None,
        )

    def test_filter_outsideOfRequest_setsEmptyContext(self):
        record = self._build_record()

        RequestLogContextFilter().filter(record)

        self.assertEqual("", record.request_context)

    def test_filter_insideRequest_setsRequestContext(self):
        record = self._build_record()
        token = RequestLogContextMiddleware.context.set(" [GET /path req=12345678]")
        self.addCleanup(RequestLogContextMiddleware.context.reset, token)

        RequestLogContextFilter().filter(record)

        self.assertEqual(" [GET /path req=12345678]", record.request_context)
