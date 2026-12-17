import datetime
import functools
import re
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.utils import timezone
from localflavor.generic.validators import IBANValidator
from lxml import etree
from lxml.etree import Element
from nanoid import generate
from unidecode import unidecode

from tapir.configuration.parameter import get_parameter_value
from tapir.core.models import ID_LENGTH
from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.services.account_identifier_normalizer import (
    AccountIdentifierNormalizer,
)
from tapir.payments.services.month_payment_builder_utils import MonthPaymentBuilderUtils
from tapir.payments.services.payment_parameter_validator import (
    PaymentParameterValidator,
)
from tapir.payments.services.payment_export_intended_use_builder import (
    PaymentExportIntendedUseBuilder,
)
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_now


class Pain008XmlGenericException(Exception):
    def __init__(self, message: str):
        self.message = message


class Pain008XmlSinglePaymentException(Pain008XmlGenericException):
    pass


class Pain008XmlGlobalException(Pain008XmlGenericException):
    pass


class Pain008XmlStringGenerator:
    # Generates payment files according to ISO20022 pain.008.001.08
    # A description of the format can be found here: https://developer.huntington.com/enterprisepayments/docs/iso-pain008
    # This PDF can also be used as reference: https://www.nacha.org/system/files/2023-12/NACHA_ISO20022_Guide_pain.008_direct_debit%208-9-23.pdf
    # search for the element names to get a definition of the fields in section "ISO 20022 File Format Table"
    # An updated version (pain.008.001.12) is available but this page https://www.gls.de/pain from the bank that most Tapir user use
    # says they user the .08 version.

    namespace = "urn:iso:std:iso:20022:tech:xsd:pain.008.001.08"
    NOT_PROVIDED = "NOTPROVIDED"
    # EPC character set for SEPA texts (EPC131-08 Implementation Guidelines, section 1.4)
    FORBIDDEN_TEXT_CHARACTERS = re.compile(r"[^A-Za-z0-9/\-?:().,'+ ]")
    MAX_NAME_LENGTH = 70
    # EPC131-08 Implementation Guidelines, section 1.5.3
    MANDATE_REFERENCE_PATTERN = re.compile(r"[A-Za-z0-9+?/\-:().,' ]{1,35}")
    MIN_AMOUNT = Decimal("0.01")

    @classmethod
    def build_xml_string(
        cls,
        payments: list[Payment],
        cache: dict,
        collection_date: datetime.date,
    ):
        namespace_map = {
            None: cls.namespace,
            "xsi": "http://www.w3.org/2001/XMLSchema-instance",
        }
        document = cls._create_element("Document", nsmap=namespace_map)

        document.set(
            etree.QName("http://www.w3.org/2001/XMLSchema-instance", "schemaLocation"),
            f"{cls.namespace} pain.008.001.08.xsd",
        )

        container = cls._append_element(document, "CstmrDrctDbtInitn")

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
                collection_date=collection_date,
            )
        )

        errors = cls._validate_document(document)
        if len(errors) > 0:
            raise Pain008XmlGlobalException(", ".join(errors))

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
    def validate_single_payment(
        cls, payment: Payment, cache: dict, collection_date: datetime.date
    ):
        member = payment.mandate_ref.member
        member_display_name = (
            f"{member.first_name} {member.last_name} #{member.member_no}"
        )
        if not member.iban:
            raise Pain008XmlSinglePaymentException(
                f"Mitglied {member_display_name} hat kein IBAN"
            )
        try:
            IBANValidator()(AccountIdentifierNormalizer.normalize(member.iban))
        except ValidationError as error:
            error_message = " ".join(error.messages)
            raise Pain008XmlSinglePaymentException(
                f"Mitglied {member_display_name}: {error_message}"
            )

        if not member.account_owner:
            raise Pain008XmlSinglePaymentException(
                f"Mitglied {member_display_name} hat kein Kontoinhaber"
            )
        if not member.sepa_consent:
            raise Pain008XmlSinglePaymentException(
                f"Mitglied {member_display_name} hat das SEPA-Verfahren nicht zugestimmt"
            )

        if payment.amount < cls.MIN_AMOUNT:
            raise Pain008XmlSinglePaymentException(
                f"Die Zahlung für {member_display_name} beträgt weniger als 0,01€"
            )

        if not cls.is_mandate_reference_valid(payment.mandate_ref.ref):
            raise Pain008XmlSinglePaymentException(
                f"Mitglied {member_display_name}: Die Mandatsreferenz '{payment.mandate_ref.ref}' ist ungültig. "
                f"Erlaubt sind bis zu 35 Zeichen aus a-z, A-Z, 0-9, Leerzeichen und / - ? : ( ) . , ' +, "
                f"ohne / am Anfang oder Ende und ohne //."
            )

        try:
            cls.build_xml_string(
                payments=[payment],
                cache=cache,
                collection_date=collection_date,
            )
        except Pain008XmlGlobalException:
            raise
        except Exception as error:
            raise Pain008XmlSinglePaymentException(
                f"Error when building XML for payment: {payment}: {error}"
            )

    @classmethod
    def is_mandate_reference_valid(cls, mandate_reference: str) -> bool:
        return (
            cls.MANDATE_REFERENCE_PATTERN.fullmatch(mandate_reference) is not None
            and not mandate_reference.startswith("/")
            and not mandate_reference.endswith("/")
            and "//" not in mandate_reference
        )

    @classmethod
    def _build_payments(
        cls,
        cache: dict,
        payments: list[Payment],
        document_id: str,
        collection_date: datetime.date,
    ):
        payments_container = cls._create_element("PmtInf")

        cls._add_payments_header(
            cache=cache,
            payments=payments,
            payments_container=payments_container,
            document_id=document_id,
            collection_date=collection_date,
        )

        for payment in payments:
            cls._add_payment(
                payments_container=payments_container, payment=payment, cache=cache
            )

        return payments_container

    @classmethod
    def _add_payment(cls, payments_container, payment: Payment, cache: dict):
        direct_debit_transaction_info = cls._append_element(
            payments_container, "DrctDbtTxInf"
        )

        payment_id = cls._append_element(direct_debit_transaction_info, "PmtId")
        end_to_end_id = cls._append_element(payment_id, "EndToEndId")
        end_to_end_id.text = generate(
            size=ID_LENGTH,
            alphabet="0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
        )

        instructed_amount = cls._append_element(
            direct_debit_transaction_info, "InstdAmt"
        )
        instructed_amount.set("Ccy", "EUR")
        instructed_amount.text = cls._format_currency(payment.amount)

        direct_debit_transaction = cls._append_element(
            direct_debit_transaction_info, "DrctDbtTx"
        )
        mandate_related_information = cls._append_element(
            direct_debit_transaction, "MndtRltdInf"
        )
        mandate_id = cls._append_element(mandate_related_information, "MndtId")
        mandate_id.text = payment.mandate_ref.ref
        date_of_signature = cls._append_element(
            mandate_related_information, "DtOfSgntr"
        )
        date_of_signature.text = cls._format_date(
            timezone.localtime(payment.mandate_ref.member.sepa_consent).date()
        )

        debitor_agent = cls._append_element(direct_debit_transaction_info, "DbtrAgt")
        debitor_institution_id = cls._append_element(debitor_agent, "FinInstnId")
        debitor_institution_other = cls._append_element(debitor_institution_id, "Othr")
        debitor_institution_other_id = cls._append_element(
            debitor_institution_other, "Id"
        )
        debitor_institution_other_id.text = cls.NOT_PROVIDED

        debitor = cls._append_element(direct_debit_transaction_info, "Dbtr")
        debitor_name = cls._append_element(debitor, "Nm")
        debitor_name.text = cls.sanitize_name(payment.mandate_ref.member.account_owner)

        debitor_account = cls._append_element(direct_debit_transaction_info, "DbtrAcct")
        debitor_account_id = cls._append_element(debitor_account, "Id")
        debitor_iban = cls._append_element(debitor_account_id, "IBAN")
        debitor_iban.text = AccountIdentifierNormalizer.normalize(
            payment.mandate_ref.member.iban
        )

        remittance_information = cls._append_element(
            direct_debit_transaction_info, "RmtInf"
        )
        unstructured = cls._append_element(remittance_information, "Ustrd")
        unstructured.text = cls.sanitize_text(
            PaymentExportIntendedUseBuilder.build_intended_use(
                payment=payment,
                is_contracts=payment.type != PAYMENT_TYPE_COOP_SHARES,
                cache=cache,
            )
        )

    @classmethod
    def _add_payments_header(
        cls,
        cache: dict,
        payments_container,
        payments: list[Payment],
        document_id: str,
        collection_date: datetime.date,
    ):
        payment_id = cls._append_element(payments_container, "PmtInfId")
        payment_id.text = document_id

        payment_method = cls._append_element(payments_container, "PmtMtd")
        payment_method.text = "DD"

        number_of_transactions = cls._append_element(payments_container, "NbOfTxs")
        number_of_transactions.text = str(len(payments))

        control_sum_element = cls._append_element(payments_container, "CtrlSum")
        control_sum_element.text = cls._get_control_sum(payments)

        payment_type_information = cls._append_element(payments_container, "PmtTpInf")

        service_level = cls._append_element(payment_type_information, "SvcLvl")
        service_code = cls._append_element(service_level, "Cd")
        service_code.text = "SEPA"
        local_instrument = cls._append_element(payment_type_information, "LclInstrm")
        instrument_code = cls._append_element(local_instrument, "Cd")
        instrument_code.text = "CORE"
        sequence_type = cls._append_element(payment_type_information, "SeqTp")
        sequence_type.text = "RCUR"

        requested_collection_date = cls._append_element(
            payments_container, "ReqdColltnDt"
        )
        due_date = MonthPaymentBuilderUtils.get_payment_due_date_on_month(
            collection_date, cache
        )
        requested_collection_date.text = cls._format_date(due_date)

        creditor = cls._append_element(payments_container, "Cdtr")
        creditor_name = cls._append_element(creditor, "Nm")
        creditor_name.text = cls.sanitize_name(
            get_parameter_value(key=ParameterKeys.SITE_NAME, cache=cache)
        )

        creditor_account = cls._append_element(payments_container, "CdtrAcct")
        creditor_id = cls._append_element(creditor_account, "Id")
        creditor_iban = cls._append_element(creditor_id, "IBAN")
        creditor_iban.text = AccountIdentifierNormalizer.normalize(
            get_parameter_value(
                key=ParameterKeys.PAYMENT_ORGANISATION_IBAN, cache=cache
            )
        )

        if len(creditor_iban.text) == 0:
            raise Pain008XmlGlobalException(
                "Der Parameter 'IBAN der Organisation' muss in der Konfig gesetzt werden"
            )

        creditor_agent = cls._append_element(payments_container, "CdtrAgt")
        financial_institution_id_container = cls._append_element(
            creditor_agent, "FinInstnId"
        )
        bic = AccountIdentifierNormalizer.normalize(
            get_parameter_value(key=ParameterKeys.PAYMENT_ORGANISATION_BIC, cache=cache)
        )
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

        chrg_br = cls._append_element(
            payments_container, "ChrgBr"
        )  # could not find what this one means
        chrg_br.text = "SLEV"

        creditor_scheme = cls._append_element(payments_container, "CdtrSchmeId")
        creditor_scheme_id = cls._append_element(creditor_scheme, "Id")
        creditor_private_identification = cls._append_element(
            creditor_scheme_id, "PrvtId"
        )
        creditor_other = cls._append_element(creditor_private_identification, "Othr")
        creditor_id = cls._append_element(creditor_other, "Id")
        creditor_id.text = get_parameter_value(
            key=ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER, cache=cache
        )
        if len(creditor_id.text.strip()) == 0:
            raise Pain008XmlGlobalException(
                "Der Parameter 'Gläubiger-Identifikationsnummer' muss in der Konfig gesetzt werden"
            )
        if not PaymentParameterValidator.is_creditor_identifier_valid(creditor_id.text):
            raise Pain008XmlGlobalException(
                f"Der Parameter 'Gläubiger-Identifikationsnummer' in der Konfig ist ungültig: '{creditor_id.text}'. "
                f"Erwartet wird z.B. 'DE98ZZZ09999999999', ohne Leerzeichen."
            )
        creditor_scheme_name = cls._append_element(creditor_other, "SchmeNm")
        creditor_scheme_proprietary = cls._append_element(creditor_scheme_name, "Prtry")
        creditor_scheme_proprietary.text = "SEPA"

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
        # pain.008.001.08.xsd and pain.008.001.12.xsd are the generic ISO 20022 schemas.
        # pain.008.001.08_GBIC_5.xsd is the Deutsche Kreditwirtschaft subset of pain.008.001.08 implementing
        # the EPC rules (https://www.ebics.de/de/datenformate/ergaenzende-dokumente). It is used because
        # banks check these rules, and every file valid against it is also valid against the ISO schema.
        path = Path(__file__).with_name("pain.008.001.08_GBIC_5.xsd")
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
        control_sum = sum([payment.amount for payment in payments], start=Decimal(0))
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
