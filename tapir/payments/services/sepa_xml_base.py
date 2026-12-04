import datetime
import functools
import re
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from localflavor.generic.validators import IBANValidator
from lxml import etree
from lxml.etree import Element
from unidecode import unidecode

from tapir.configuration.parameter import get_parameter_value
from tapir.payments.services.account_identifier_normalizer import (
    AccountIdentifierNormalizer,
)
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_now


class SepaXmlGenericException(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class SepaXmlGeneratorBase:
    namespace: str
    schema_file_name: str
    container_tag: str
    global_exception_class: type[SepaXmlGenericException]
    single_payment_exception_class: type[SepaXmlGenericException]

    NOT_PROVIDED = "NOTPROVIDED"

    # EPC character set for SEPA texts (EPC131-08 Implementation Guidelines, section 1.4)
    FORBIDDEN_TEXT_CHARACTERS = re.compile(r"[^A-Za-z0-9/\-?:().,'+ ]")
    MAX_NAME_LENGTH = 70
    MIN_AMOUNT = Decimal("0.01")

    @classmethod
    def _build_xml_string(
        cls,
        payments: list[Payment],
        cache: dict,
        reference_date: datetime.date,
    ):
        namespace_map = {
            None: cls.namespace,
            "xsi": "http://www.w3.org/2001/XMLSchema-instance",
        }
        document = cls._create_element("Document", nsmap=namespace_map)
        document.set(
            etree.QName("http://www.w3.org/2001/XMLSchema-instance", "schemaLocation"),
            f"{cls.namespace} {cls.schema_file_name}",
        )

        container = cls._append_element(document, cls.container_tag)
        document_id = cls._get_document_id(get_now(cache=cache))
        container.append(
            cls._build_global_header(
                payments=payments, cache=cache, document_id=document_id
            )
        )
        container.append(
            cls._build_payments(
                payments=payments,
                cache=cache,
                document_id=document_id,
                reference_date=reference_date,
            )
        )

        errors = cls._validate_document(document)
        if len(errors) > 0:
            raise cls.global_exception_class(", ".join(errors))

        return etree.tostring(
            document, pretty_print=True, xml_declaration=True, encoding="UTF-8"
        )

    @classmethod
    def sanitize_text(cls, text: str) -> str:
        # Unidecode converts ö to o, not oe, so we convert german characters first.
        replacements = {
            "Ö": "Oe",
            "ö": "oe",
            "Ä": "Ae",
            "ä": "ae",
            "Ü": "Ue",
            "ü": "ue",
            "&": "und",
        }
        updated_string = text
        for before, after in replacements.items():
            updated_string = updated_string.replace(before, after)

        updated_string = unidecode(updated_string)
        updated_string = cls.FORBIDDEN_TEXT_CHARACTERS.sub(" ", updated_string)
        return " ".join(updated_string.split())

    @classmethod
    def sanitize_name(cls, name: str) -> str:
        return cls.sanitize_text(name)[: cls.MAX_NAME_LENGTH].rstrip()

    @classmethod
    def _validate_single_payment(
        cls, payment: Payment, cache: dict, reference_date: datetime.date
    ):
        member = payment.mandate_ref.member
        member_display_name = (
            f"{member.first_name} {member.last_name} #{member.member_no}"
        )
        cls._validate_member_bank_details(
            member=member, member_display_name=member_display_name
        )
        cls._validate_payment(payment=payment, member_display_name=member_display_name)

        try:
            cls._build_xml_string(
                payments=[payment],
                cache=cache,
                reference_date=reference_date,
            )
        except cls.global_exception_class:
            raise
        except Exception as error:
            raise cls.single_payment_exception_class(
                f"Error when building XML for payment: {payment}: {error}"
            )

    @classmethod
    def _validate_member_bank_details(cls, member, member_display_name: str):
        if not member.iban:
            raise cls.single_payment_exception_class(
                f"Mitglied {member_display_name} hat kein IBAN"
            )
        try:
            IBANValidator()(AccountIdentifierNormalizer.normalize(member.iban))
        except ValidationError as error:
            error_message = " ".join(error.messages)
            raise cls.single_payment_exception_class(
                f"Mitglied {member_display_name}: {error_message}"
            )

        if not member.account_owner:
            raise cls.single_payment_exception_class(
                f"Mitglied {member_display_name} hat kein Kontoinhaber"
            )

    @classmethod
    def _build_payments(
        cls,
        cache: dict,
        payments: list[Payment],
        document_id: str,
        reference_date: datetime.date,
    ):
        payments_container = cls._create_element("PmtInf")

        cls._add_payments_header(
            cache=cache,
            payments=payments,
            payments_container=payments_container,
            document_id=document_id,
            reference_date=reference_date,
        )

        for payment in payments:
            cls._add_payment(
                payments_container=payments_container, payment=payment, cache=cache
            )

        return payments_container

    @classmethod
    def _build_global_header(
        cls, cache: dict, payments: list[Payment], document_id: str
    ):
        header = cls._create_element("GrpHdr")

        message_id = cls._append_element(header, "MsgId")
        message_id.text = document_id

        timestamp = cls._append_element(header, "CreDtTm")
        timestamp.text = get_now(cache=cache).isoformat()

        number_of_transactions = cls._append_element(header, "NbOfTxs")
        number_of_transactions.text = str(len(payments))

        control_sum_element = cls._append_element(header, "CtrlSum")
        control_sum_element.text = cls._get_control_sum(payments)

        initiator = cls._append_element(header, "InitgPty")
        name = cls._append_element(initiator, "Nm")
        name.text = cls.sanitize_name(
            get_parameter_value(key=ParameterKeys.SITE_NAME, cache=cache)
        )

        return header

    @classmethod
    @functools.cache
    def _get_schema(cls) -> etree.XMLSchema:
        path = Path(__file__).with_name(cls.schema_file_name)
        with path.open("rb") as file:
            schema_root = etree.XML(file.read())

        return etree.XMLSchema(schema_root)

    @classmethod
    def _validate_document(cls, document: Element) -> list[str]:
        schema = cls._get_schema()
        if schema.validate(document):
            return []
        return [error.message for error in schema.error_log]

    @classmethod
    def _get_document_id(cls, timestamp: datetime.datetime):
        return f"Tapir-{timestamp.strftime('%Y%m%d%H%M%S%f')}"

    @classmethod
    def _format_currency(cls, amount: Decimal):
        return f"{amount:.2f}"

    @classmethod
    def _format_date(cls, date: datetime.date):
        return date.strftime("%Y-%m-%d")

    @classmethod
    def _create_element(cls, tag, **kwargs):
        return etree.Element(f"{{{cls.namespace}}}{tag}", **kwargs)

    @classmethod
    def _append_element(cls, parent, tag, **kwargs):
        return etree.SubElement(parent, f"{{{cls.namespace}}}{tag}", **kwargs)
