import datetime
import functools
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from localflavor.generic.validators import IBANValidator
from lxml import etree
from lxml.etree import Element
from nanoid import generate
from unidecode import unidecode

from tapir.configuration.parameter import get_parameter_value
from tapir.core.models import ID_LENGTH
from tapir.payments.services.payment_export_intended_use_builder import (
    PaymentExportIntendedUseBuilder,
)
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_now


class Pain001XmlGenericException(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class Pain001XmlSinglePaymentException(Pain001XmlGenericException):
    pass


class Pain001XmlGlobalException(Pain001XmlGenericException):
    pass


class Pain001XmlStringGenerator:
    # Generates SEPA credit transfer files according to ISO20022 pain.001.001.09 (GLS format).
    namespace = "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09"
    NOT_PROVIDED = "NOTPROVIDED"

    @classmethod
    def build_xml_string(
        cls,
        payments: list[Payment],
        cache: dict,
        execution_date: datetime.date,
    ):
        namespace_map = {
            None: cls.namespace,
            "xsi": "http://www.w3.org/2001/XMLSchema-instance",
        }
        document = cls._create_element("Document", nsmap=namespace_map)
        document.set(
            etree.QName("http://www.w3.org/2001/XMLSchema-instance", "schemaLocation"),
            f"{cls.namespace} pain.001.001.09.xsd",
        )

        container = cls._append_element(document, "CstmrCdtTrfInitn")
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
                execution_date=execution_date,
            )
        )

        errors = cls._validate_document(document)
        if len(errors) > 0:
            raise Pain001XmlGlobalException(", ".join(errors))

        document_as_bytes = etree.tostring(
            document, pretty_print=True, xml_declaration=True, encoding="UTF-8"
        )
        document_as_string = document_as_bytes.decode()
        document_as_string = cls.replace_special_characters(document_as_string)
        return document_as_string.encode()

    @classmethod
    def replace_special_characters(cls, document_as_string: str):
        replacements = {
            "Ö": "Oe",
            "ö": "oe",
            "Ä": "Ae",
            "ä": "ae",
            "Ü": "Ue",
            "ü": "ue",
            "&amp;": "und",
            "&": "und",
        }
        updated_string = document_as_string
        for before, after in replacements.items():
            updated_string = updated_string.replace(before, after)

        updated_string = unidecode(updated_string)
        return " ".join(updated_string.split())

    @classmethod
    def validate_single_payment(
        cls, payment: Payment, cache: dict, execution_date: datetime.date
    ):
        member = payment.mandate_ref.member
        member_display_name = (
            f"{member.first_name} {member.last_name} #{member.member_no}"
        )
        if not member.iban:
            raise Pain001XmlSinglePaymentException(
                f"Mitglied {member_display_name} hat kein IBAN"
            )
        try:
            IBANValidator()(member.iban)
        except ValidationError as error:
            error_message = " ".join(error.messages)
            raise Pain001XmlSinglePaymentException(
                f"Mitglied {member_display_name}: {error_message}"
            )

        if not member.account_owner:
            raise Pain001XmlSinglePaymentException(
                f"Mitglied {member_display_name} hat kein Kontoinhaber"
            )

        if payment.amount >= Decimal(0):
            raise Pain001XmlSinglePaymentException(
                f"Die Auszahlung für {member_display_name} ist nicht negativ"
            )

        try:
            cls.build_xml_string(
                payments=[payment],
                cache=cache,
                execution_date=execution_date,
            )
        except Pain001XmlGlobalException:
            raise
        except Exception as error:
            raise Pain001XmlSinglePaymentException(
                f"Error when building XML for payment: {payment}: {error}"
            )

    @classmethod
    def _build_payments(
        cls,
        cache: dict,
        payments: list[Payment],
        document_id: str,
        execution_date: datetime.date,
    ):
        payments_container = cls._create_element("PmtInf")

        cls._add_payments_header(
            cache=cache,
            payments=payments,
            payments_container=payments_container,
            document_id=document_id,
            execution_date=execution_date,
        )

        for payment in payments:
            cls._add_payment(
                payments_container=payments_container, payment=payment, cache=cache
            )

        return payments_container

    @classmethod
    def _add_payment(cls, payments_container, payment: Payment, cache: dict):
        credit_transfer_transaction_info = cls._append_element(
            payments_container, "CdtTrfTxInf"
        )

        payment_id = cls._append_element(credit_transfer_transaction_info, "PmtId")
        end_to_end_id = cls._append_element(payment_id, "EndToEndId")
        end_to_end_id.text = generate(
            size=ID_LENGTH,
            alphabet="0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
        )

        amount = cls._append_element(credit_transfer_transaction_info, "Amt")
        instructed_amount = cls._append_element(amount, "InstdAmt")
        instructed_amount.set("Ccy", "EUR")
        instructed_amount.text = cls._format_currency(abs(payment.amount))

        creditor_agent = cls._append_element(
            credit_transfer_transaction_info, "CdtrAgt"
        )
        creditor_institution_id = cls._append_element(creditor_agent, "FinInstnId")
        creditor_institution_other = cls._append_element(
            creditor_institution_id, "Othr"
        )
        creditor_institution_other_id = cls._append_element(
            creditor_institution_other, "Id"
        )
        creditor_institution_other_id.text = cls.NOT_PROVIDED

        creditor = cls._append_element(credit_transfer_transaction_info, "Cdtr")
        creditor_name = cls._append_element(creditor, "Nm")
        creditor_name.text = (
            f"{payment.mandate_ref.member.first_name} "
            f"{payment.mandate_ref.member.last_name}"
        )

        creditor_account = cls._append_element(
            credit_transfer_transaction_info, "CdtrAcct"
        )
        creditor_account_id = cls._append_element(creditor_account, "Id")
        creditor_iban = cls._append_element(creditor_account_id, "IBAN")
        creditor_iban.text = payment.mandate_ref.member.iban

        remittance_information = cls._append_element(
            credit_transfer_transaction_info, "RmtInf"
        )
        unstructured = cls._append_element(remittance_information, "Ustrd")
        unstructured.text = PaymentExportIntendedUseBuilder.build_intended_use(
            payment=payment,
            is_contracts=False,
            cache=cache,
            is_payout=True,
        )

    @classmethod
    def _add_payments_header(
        cls,
        cache: dict,
        payments_container,
        payments: list[Payment],
        document_id: str,
        execution_date: datetime.date,
    ):
        payment_id = cls._append_element(payments_container, "PmtInfId")
        payment_id.text = document_id

        payment_method = cls._append_element(payments_container, "PmtMtd")
        payment_method.text = "TRF"

        number_of_transactions = cls._append_element(payments_container, "NbOfTxs")
        number_of_transactions.text = str(len(payments))

        control_sum_element = cls._append_element(payments_container, "CtrlSum")
        control_sum_element.text = cls._get_control_sum(payments)

        payment_type_information = cls._append_element(payments_container, "PmtTpInf")
        service_level = cls._append_element(payment_type_information, "SvcLvl")
        service_code = cls._append_element(service_level, "Cd")
        service_code.text = "SEPA"

        requested_execution_date = cls._append_element(
            payments_container, "ReqdExctnDt"
        )
        requested_execution_date_date = cls._append_element(
            requested_execution_date, "Dt"
        )
        requested_execution_date_date.text = cls._format_date(execution_date)

        debtor = cls._append_element(payments_container, "Dbtr")
        debtor_name = cls._append_element(debtor, "Nm")
        debtor_name.text = get_parameter_value(key=ParameterKeys.SITE_NAME, cache=cache)

        debtor_account = cls._append_element(payments_container, "DbtrAcct")
        debtor_account_id = cls._append_element(debtor_account, "Id")
        debtor_iban = cls._append_element(debtor_account_id, "IBAN")
        debtor_iban.text = get_parameter_value(
            key=ParameterKeys.PAYMENT_ORGANISATION_IBAN, cache=cache
        ).replace(" ", "")

        if len(debtor_iban.text.strip()) == 0:
            raise Pain001XmlGlobalException(
                "Der Parameter 'IBAN der Organisation' muss in der Konfig gesetzt werden"
            )

        debtor_agent = cls._append_element(payments_container, "DbtrAgt")
        financial_institution_id_container = cls._append_element(
            debtor_agent, "FinInstnId"
        )
        bic = get_parameter_value(
            key=ParameterKeys.PAYMENT_ORGANISATION_BIC, cache=cache
        ).strip()
        if bic == "":
            financial_institution_other = cls._append_element(
                financial_institution_id_container, "Othr"
            )
            financial_institution_id = cls._append_element(
                financial_institution_other, "Id"
            )
            financial_institution_id.text = cls.NOT_PROVIDED
        else:
            financial_institution_bic = cls._append_element(
                financial_institution_id_container, "BICFI"
            )
            financial_institution_bic.text = bic

        charge_bearer = cls._append_element(payments_container, "ChrgBr")
        charge_bearer.text = "SLEV"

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
        name.text = get_parameter_value(key=ParameterKeys.SITE_NAME, cache=cache)

        return header

    @classmethod
    @functools.cache
    def _get_schema(cls) -> etree.XMLSchema:
        path = Path(__file__).with_name("pain.001.001.09.xsd")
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
    def _get_control_sum(cls, payments: list[Payment]):
        control_sum = sum(
            [abs(payment.amount) for payment in payments], start=Decimal(0)
        )
        return cls._format_currency(control_sum)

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
