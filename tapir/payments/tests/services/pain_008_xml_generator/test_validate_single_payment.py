import datetime
from decimal import Decimal

from tapir.payments.services.pain_008_xml_string_generator import (
    Pain008XmlStringGenerator,
    Pain008XmlSinglePaymentException,
)
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestValidateSinglePayment(TapirUnitTest):
    def test_validateSinglePayment_invalidIban_raisesSinglePaymentException(self):
        payment = PaymentFactory.build(
            mandate_ref__member__first_name="John",
            mandate_ref__member__last_name="Doe",
            mandate_ref__member__member_no=12,
            mandate_ref__member__iban="DE00123456781234567890",
        )

        with self.assertRaisesMessage(
            Pain008XmlSinglePaymentException, "Mitglied John Doe #12: Ungültige IBAN."
        ):
            Pain008XmlStringGenerator.validate_single_payment(
                payment=payment, cache={}, collection_date=datetime.date(2026, 1, 1)
            )

    def test_validateSinglePayment_ibanHasSpacesAndLowercase_noException(self):
        cache = {}
        for key, value in [
            (ParameterKeys.SITE_NAME, "Test-site-name"),
            (ParameterKeys.PAYMENT_ORGANISATION_IBAN, "DE60500105172436256838"),
            (ParameterKeys.PAYMENT_ORGANISATION_BIC, ""),
            (ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER, "DE98ZZZ09999999999"),
            (ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, False),
            (ParameterKeys.PAYMENT_DUE_DAY, 14),
        ]:
            mock_parameter_value(cache=cache, key=key, value=value)
        payment = PaymentFactory.build(
            amount=Decimal("10"),
            mandate_ref__member__iban="de89 3704 0044 0532 0130 00",
        )

        Pain008XmlStringGenerator.validate_single_payment(
            payment=payment, cache=cache, collection_date=datetime.date(2026, 1, 1)
        )
