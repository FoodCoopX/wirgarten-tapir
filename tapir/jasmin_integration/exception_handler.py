from core.exception_handler import jasmin_exception_handler
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class JasminAwareExceptionHandler:
    """Jasmin's views get the error format and statuses Jasmin's frontend expects,
    Tapir's views keep DRF's default."""

    JASMIN_MODULE_PREFIXES = ("apps.", "core.")

    @classmethod
    def handle(cls, exc: Exception, context: dict) -> Response | None:
        view = context.get("view")
        if view is not None and type(view).__module__.startswith(
            cls.JASMIN_MODULE_PREFIXES
        ):
            return jasmin_exception_handler(exc, context)
        return drf_exception_handler(exc, context)


handle_exception = JasminAwareExceptionHandler.handle
