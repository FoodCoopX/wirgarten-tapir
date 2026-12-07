from unittest.mock import MagicMock

from django.contrib.auth.models import AnonymousUser
from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory

from tapir.core.log_context.request_log_context_middleware import (
    RequestLogContextMiddleware,
)
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestRequestLogContextMiddleware(TapirUnitTest):
    def test_call_contextDuringRequest_containsMethodPathUserAndRequestId(self):
        member = MemberFactory.build(pk=17)
        request = RequestFactory().post("/some/path")
        request.user = member
        seen_context = []

        def get_response(_: HttpRequest) -> HttpResponse:
            seen_context.append(RequestLogContextMiddleware.context.get())
            return HttpResponse()

        RequestLogContextMiddleware(get_response)(request)

        self.assertRegex(
            seen_context[0], r"^ \[POST /some/path user=17 req=[0-9a-f]{8}\]$"
        )

    def test_buildContext_anonymousUser_contextMarksUserAsAnonymous(self):
        request = RequestFactory().get("/some/path")
        request.user = AnonymousUser()

        context = RequestLogContextMiddleware._build_context(request=request)

        self.assertRegex(
            context, r"^ \[GET /some/path user=anonymous req=[0-9a-f]{8}\]$"
        )

    def test_call_afterRequest_contextIsReset(self):
        request = RequestFactory().get("/some/path")
        request.user = AnonymousUser()
        get_response = MagicMock(return_value=HttpResponse())

        RequestLogContextMiddleware(get_response)(request)

        self.assertEqual("", RequestLogContextMiddleware.context.get())

    def test_call_viewRaises_contextIsReset(self):
        request = RequestFactory().get("/some/path")
        request.user = AnonymousUser()
        get_response = MagicMock(side_effect=ValueError("view failed"))

        with self.assertRaisesMessage(ValueError, "view failed"):
            RequestLogContextMiddleware(get_response)(request)

        self.assertEqual("", RequestLogContextMiddleware.context.get())
