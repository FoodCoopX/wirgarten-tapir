from tapir.payments.services.pain_001_xml_string_generator import (
    Pain001XmlGenericException,
    Pain001XmlGlobalException,
    Pain001XmlSinglePaymentException,
    Pain001XmlStringGenerator,
)
from tapir.payments.services.sepa_xml_file_creator_base import SepaXmlFileCreatorBase
from tapir.wirgarten.service.file_export import export_file


class Pain001XmlFileCreator(SepaXmlFileCreatorBase):
    xml_string_generator = Pain001XmlStringGenerator
    global_exception_class = Pain001XmlGlobalException
    single_payment_exception_class = Pain001XmlSinglePaymentException
    generic_exception_class = Pain001XmlGenericException
    reference_date_parameter = "execution_date"

    @classmethod
    def build_xml_string_with_valid_payments_and_errors_for_invalid_payments(
        cls, payments, execution_date, cache
    ):
        return super().build_xml_string_with_valid_payments_and_errors_for_invalid_payments(
            payments=payments, cache=cache, reference_date=execution_date
        )

    @classmethod
    def _export_file(cls, **kwargs):
        return export_file(**kwargs)
