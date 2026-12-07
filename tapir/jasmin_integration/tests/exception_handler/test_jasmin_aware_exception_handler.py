from apps.commissioning.viewsets.delivery_viewsets import DeliveryStationViewSet
from core.errors import InvalidQueryParam
from django.core.exceptions import ValidationError

from tapir.jasmin_integration.exception_handler import JasminAwareExceptionHandler
from tapir.jasmin_integration.views import JasminLoginView
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestJasminAwareExceptionHandler(TapirUnitTest):
    def test_handle_jasminErrorInJasminView_returnsJasminsStatusAndMessage(self):
        response = JasminAwareExceptionHandler.handle(
            InvalidQueryParam("Missing required query parameter: 'year'"),
            {"view": DeliveryStationViewSet()},
        )

        self.assertEqual(400, response.status_code)
        self.assertEqual(
            "Missing required query parameter: 'year'", response.data["message"]
        )

    def test_handle_djangoValidationErrorInJasminView_returns400(self):
        response = JasminAwareExceptionHandler.handle(
            ValidationError("Invalid value"), {"view": DeliveryStationViewSet()}
        )

        self.assertEqual(400, response.status_code)

    def test_handle_jasminErrorInTapirView_leavesItToDrfsDefault(self):
        response = JasminAwareExceptionHandler.handle(
            InvalidQueryParam("Missing required query parameter: 'year'"),
            {"view": JasminLoginView()},
        )

        self.assertIsNone(response)
