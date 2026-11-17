from tapir.payments.services.pain_008_xml_string_generator import (
    Pain008XmlGenericException,
    Pain008XmlGlobalException,
    Pain008XmlSinglePaymentException,
    Pain008XmlStringGenerator,
)
from tapir.payments.services.sepa_xml_file_creator_base import SepaXmlFileCreatorBase
from tapir.wirgarten.service.file_export import export_file


class Pain008XmlFileCreator(SepaXmlFileCreatorBase):
    xml_string_generator = Pain008XmlStringGenerator
    global_exception_class = Pain008XmlGlobalException
    single_payment_exception_class = Pain008XmlSinglePaymentException
    generic_exception_class = Pain008XmlGenericException
    reference_date_parameter = "collection_date"

    @classmethod
    def build_xml_string_with_valid_payments_and_errors_for_invalid_payments(
        cls, payments, collection_date, cache
    ):
        return super().build_xml_string_with_valid_payments_and_errors_for_invalid_payments(
            payments=payments, cache=cache, reference_date=collection_date
        )

    @classmethod
    def _export_file(cls, **kwargs):
        return export_file(**kwargs)
