import datetime
from decimal import Decimal

from tapir.payments.services.pain_008_xml_string_generator import (
    Pain008XmlStringGenerator,
    Pain008XmlSinglePaymentException,
)
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestValidateSinglePayment(TapirUnitTest):
    def setUp(self) -> None:
        self.cache = {}
        for key, value in [
            (ParameterKeys.SITE_NAME, "Test-site-name"),
            (ParameterKeys.PAYMENT_ORGANISATION_IBAN, "DE60500105172436256838"),
            (ParameterKeys.PAYMENT_ORGANISATION_BIC, ""),
            (ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER, "DE98ZZZ09999999999"),
            (ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, False),
            (ParameterKeys.PAYMENT_DUE_DAY, 14),
        ]:
            mock_parameter_value(cache=self.cache, key=key, value=value)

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
            self._validate(payment)

    def test_validateSinglePayment_ibanHasSpacesAndLowercase_noException(self):
        payment = PaymentFactory.build(
            amount=Decimal("10"),
            mandate_ref__member__iban="de89 3704 0044 0532 0130 00",
        )

        self._validate(payment)

    def test_validateSinglePayment_amountIsZero_raisesSinglePaymentException(self):
        payment = PaymentFactory.build(
            amount=Decimal("0"),
            mandate_ref__member__first_name="John",
            mandate_ref__member__last_name="Doe",
            mandate_ref__member__member_no=12,
        )

        with self.assertRaisesMessage(
            Pain008XmlSinglePaymentException,
            "Die Zahlung für John Doe #12 beträgt weniger als 0,01€",
        ):
            self._validate(payment)

    def test_validateSinglePayment_amountIsOneCent_noException(self):
        payment = PaymentFactory.build(amount=Decimal("0.01"))

        self._validate(payment)

    def test_validateSinglePayment_invalidMandateReference_raisesSinglePaymentException(
        self,
    ):
        for mandate_reference in [
            "ABC_1",
            "/ABC1",
            "ABC1/",
            "ABC//1",
            "A" * 36,
            "",
        ]:
            with self.subTest(mandate_reference=mandate_reference):
                payment = PaymentFactory.build(
                    amount=Decimal("10"),
                    mandate_ref__ref=mandate_reference,
                    mandate_ref__member__first_name="John",
                    mandate_ref__member__last_name="Doe",
                    mandate_ref__member__member_no=12,
                )

                with self.assertRaisesMessage(
                    Pain008XmlSinglePaymentException,
                    f"Mitglied John Doe #12: Die Mandatsreferenz '{mandate_reference}' ist ungültig. "
                    f"Erlaubt sind bis zu 35 Zeichen aus a-z, A-Z, 0-9, Leerzeichen und / - ? : ( ) . , ' +, "
                    f"ohne / am Anfang oder Ende und ohne //.",
                ):
                    self._validate(payment)

    def test_validateSinglePayment_mandateReferenceWithSpaceAndApostrophe_noException(
        self,
    ):
        payment = PaymentFactory.build(
            amount=Decimal("10"), mandate_ref__ref="O'Neil 12/a-b"
        )

        self._validate(payment)

    def _validate(self, payment: Payment) -> None:
        Pain008XmlStringGenerator.validate_single_payment(
            payment=payment,
            cache=self.cache,
            collection_date=datetime.date(2026, 1, 1),
        )
