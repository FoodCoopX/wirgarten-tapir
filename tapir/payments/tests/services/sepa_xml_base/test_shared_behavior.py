import datetime
from unittest.mock import patch

from tapir.payments.services.pain_001_xml_file_creator import Pain001XmlFileCreator
from tapir.payments.services.pain_001_xml_string_generator import (
    Pain001XmlGenericException,
    Pain001XmlSinglePaymentException,
    Pain001XmlStringGenerator,
)
from tapir.payments.services.pain_008_xml_file_creator import Pain008XmlFileCreator
from tapir.payments.services.pain_008_xml_string_generator import (
    Pain008XmlGenericException,
    Pain008XmlSinglePaymentException,
    Pain008XmlStringGenerator,
)
from tapir.wirgarten.tests.factories import PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestSharedBehavior(TapirUnitTest):
    def test_namespaces_areUnchanged(self):
        self.assertEqual(
            "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09",
            Pain001XmlStringGenerator.namespace,
        )
        self.assertEqual(
            "pain.001.001.09.xsd", Pain001XmlStringGenerator.schema_file_name
        )
        self.assertEqual("CstmrCdtTrfInitn", Pain001XmlStringGenerator.container_tag)

        self.assertEqual(
            "urn:iso:std:iso:20022:tech:xsd:pain.008.001.08",
            Pain008XmlStringGenerator.namespace,
        )
        self.assertEqual(
            "pain.008.001.08_GBIC_5.xsd", Pain008XmlStringGenerator.schema_file_name
        )
        self.assertEqual("CstmrDrctDbtInitn", Pain008XmlStringGenerator.container_tag)

    def test_validateSinglePayment_missingAccountOwner_raisesGeneratorSpecificException(
        self,
    ):
        payment = PaymentFactory.build(
            mandate_ref__member__iban="DE89370400440532013000",
            mandate_ref__member__account_owner="",
            mandate_ref__member__first_name="John",
            mandate_ref__member__last_name="Doe",
            mandate_ref__member__member_no=12,
        )

        with self.assertRaisesMessage(
            Pain001XmlSinglePaymentException,
            "Mitglied John Doe #12 hat kein Kontoinhaber",
        ):
            Pain001XmlStringGenerator.validate_single_payment(
                payment=payment, cache={}, execution_date=datetime.date(2026, 1, 1)
            )

        with self.assertRaisesMessage(
            Pain008XmlSinglePaymentException,
            "Mitglied John Doe #12 hat kein Kontoinhaber",
        ):
            Pain008XmlStringGenerator.validate_single_payment(
                payment=payment, cache={}, collection_date=datetime.date(2026, 1, 1)
            )

    def test_buildXmlStringWithValidPaymentsAndErrorsForInvalidPayments_somePaymentsFail_buildsOnlyValidPayments(
        self,
    ):
        for (
            creator,
            generator,
            single_payment_exception_class,
            reference_date_parameter,
        ) in (
            (
                Pain001XmlFileCreator,
                Pain001XmlStringGenerator,
                Pain001XmlSinglePaymentException,
                "execution_date",
            ),
            (
                Pain008XmlFileCreator,
                Pain008XmlStringGenerator,
                Pain008XmlSinglePaymentException,
                "collection_date",
            ),
        ):
            with self.subTest(creator=creator.__name__):
                payments = PaymentFactory.build_batch(size=3)
                invalid_payment = payments[1]
                reference_date = datetime.date(2026, 1, 1)
                cache = {}

                def validate_payment(payment, **_):
                    if payment is invalid_payment:
                        raise single_payment_exception_class("invalid payment")

                with patch.object(
                    generator, "validate_single_payment", autospec=True
                ) as mock_validate_single_payment, patch.object(
                    generator, "build_xml_string", autospec=True
                ) as mock_build_xml_string:
                    mock_validate_single_payment.side_effect = validate_payment
                    mock_build_xml_string.return_value = b"test_xml"

                    xml_string, errors = (
                        creator.build_xml_string_with_valid_payments_and_errors_for_invalid_payments(
                            payments=payments,
                            cache=cache,
                            **{reference_date_parameter: reference_date},
                        )
                    )

                self.assertEqual(b"test_xml", xml_string)
                self.assertEqual(["invalid payment"], errors)
                mock_build_xml_string.assert_called_once_with(
                    payments=[payments[0], payments[2]],
                    cache=cache,
                    **{reference_date_parameter: reference_date},
                )

    def test_sendErrorMailOrRaiseException_sendMailIsFalse_raisesCreatorSpecificException(
        self,
    ):
        for creator, exception_class in (
            (Pain001XmlFileCreator, Pain001XmlGenericException),
            (Pain008XmlFileCreator, Pain008XmlGenericException),
        ):
            with self.subTest(creator=creator.__name__):
                with self.assertRaisesMessage(exception_class, "shared_reason"):
                    creator.send_error_mail_or_raise_exception(
                        reason="shared_reason",
                        file_name="test_file",
                        cache={},
                        send_mail=False,
                    )
