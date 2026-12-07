import contextvars
import uuid

from django.http import HttpRequest


class RequestLogContextMiddleware:
    context: contextvars.ContextVar[str] = contextvars.ContextVar(
        "request_log_context", default=""
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest):
        token = self.context.set(self._build_context(request=request))
        try:
            return self.get_response(request)
        finally:
            self.context.reset(token)

    @staticmethod
    def _build_context(request: HttpRequest) -> str:
        user = request.user.pk if request.user.is_authenticated else "anonymous"
        return (
            f" [{request.method} {request.path} user={user} req={uuid.uuid4().hex[:8]}]"
        )
