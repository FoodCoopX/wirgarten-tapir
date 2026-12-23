import datetime
import re
from decimal import Decimal

from django.utils import timezone
from nanoid import generate

from tapir.configuration.parameter import get_parameter_value
from tapir.core.models import ID_LENGTH
from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.services.account_identifier_normalizer import (
    AccountIdentifierNormalizer,
)
from tapir.payments.services.month_payment_builder_utils import MonthPaymentBuilderUtils
from tapir.payments.services.payment_export_intended_use_builder import (
    PaymentExportIntendedUseBuilder,
)
from tapir.payments.services.payment_parameter_validator import (
    PaymentParameterValidator,
)
from tapir.payments.services.sepa_xml_base import (
    SepaXmlGenericException,
    SepaXmlGeneratorBase,
)
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameter_keys import ParameterKeys


class Pain008XmlGenericException(SepaXmlGenericException):
    pass


class Pain008XmlSinglePaymentException(Pain008XmlGenericException):
    pass


class Pain008XmlGlobalException(Pain008XmlGenericException):
    pass


class Pain008XmlStringGenerator(SepaXmlGeneratorBase):
    # Generates payment files according to ISO20022 pain.008.001.08
    # A description of the format can be found here: https://developer.huntington.com/enterprisepayments/docs/iso-pain008
    # This PDF can also be used as reference: https://www.nacha.org/system/files/2023-12/NACHA_ISO20022_Guide_pain.008_direct_debit%208-9-23.pdf
    # search for the element names to get a definition of the fields in section "ISO 20022 File Format Table"
    # An updated version (pain.008.001.12) is available but this page https://www.gls.de/pain from the bank that most Tapir user use
    # says they user the .08 version.

    namespace = "urn:iso:std:iso:20022:tech:xsd:pain.008.001.08"
    schema_file_name = "pain.008.001.08_GBIC_5.xsd"
    container_tag = "CstmrDrctDbtInitn"
    global_exception_class = Pain008XmlGlobalException
    single_payment_exception_class = Pain008XmlSinglePaymentException
    # EPC131-08 Implementation Guidelines, section 1.5.3
    MANDATE_REFERENCE_PATTERN = re.compile(r"[A-Za-z0-9+?/\-:().,' ]{1,35}")

    @classmethod
    def build_xml_string(
        cls,
        payments: list[Payment],
        cache: dict,
        collection_date: datetime.date,
    ):
        return cls._build_xml_string(
            payments=payments, cache=cache, reference_date=collection_date
        )

    @classmethod
    def validate_single_payment(
        cls, payment: Payment, cache: dict, collection_date: datetime.date
    ):
        cls._validate_single_payment(
            payment=payment, cache=cache, reference_date=collection_date
        )

    @classmethod
    def _validate_payment(cls, payment: Payment, member_display_name: str):
        member = payment.mandate_ref.member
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

    @classmethod
    def is_mandate_reference_valid(cls, mandate_reference: str) -> bool:
        return (
            cls.MANDATE_REFERENCE_PATTERN.fullmatch(mandate_reference) is not None
            and not mandate_reference.startswith("/")
            and not mandate_reference.endswith("/")
            and "//" not in mandate_reference
        )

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
        reference_date: datetime.date,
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
            reference_date, cache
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
    def _get_control_sum(cls, payments: list[Payment]):
        control_sum = sum([payment.amount for payment in payments], start=Decimal(0))
        return cls._format_currency(control_sum)
