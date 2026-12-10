import datetime
from decimal import Decimal

from nanoid import generate

from tapir.configuration.parameter import get_parameter_value
from tapir.core.models import ID_LENGTH
from tapir.payments.services.account_identifier_normalizer import (
    AccountIdentifierNormalizer,
)
from tapir.payments.services.payment_export_intended_use_builder import (
    PaymentExportIntendedUseBuilder,
)
from tapir.payments.services.sepa_xml_base import (
    SepaXmlGenericException,
    SepaXmlGeneratorBase,
)
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameter_keys import ParameterKeys


class Pain001XmlGenericException(SepaXmlGenericException):
    pass


class Pain001XmlSinglePaymentException(Pain001XmlGenericException):
    pass


class Pain001XmlGlobalException(Pain001XmlGenericException):
    pass


class Pain001XmlStringGenerator(SepaXmlGeneratorBase):
    # Generates SEPA credit transfer files according to ISO20022 pain.001.001.09 (GLS format).
    namespace = "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09"
    schema_file_name = "pain.001.001.09.xsd"
    container_tag = "CstmrCdtTrfInitn"
    global_exception_class = Pain001XmlGlobalException
    single_payment_exception_class = Pain001XmlSinglePaymentException

    @classmethod
    def build_xml_string(
        cls,
        payments: list[Payment],
        cache: dict,
        execution_date: datetime.date,
    ):
        return cls._build_xml_string(
            payments=payments, cache=cache, reference_date=execution_date
        )

    @classmethod
    def validate_single_payment(
        cls, payment: Payment, cache: dict, execution_date: datetime.date
    ):
        cls._validate_single_payment(
            payment=payment, cache=cache, reference_date=execution_date
        )

    @classmethod
    def _validate_payment(cls, payment: Payment, member_display_name: str):
        if payment.amount >= Decimal(0):
            raise Pain001XmlSinglePaymentException(
                f"Die Auszahlung für {member_display_name} ist nicht negativ"
            )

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
        creditor_name.text = cls.sanitize_name(payment.mandate_ref.member.account_owner)

        creditor_account = cls._append_element(
            credit_transfer_transaction_info, "CdtrAcct"
        )
        creditor_account_id = cls._append_element(creditor_account, "Id")
        creditor_iban = cls._append_element(creditor_account_id, "IBAN")
        creditor_iban.text = AccountIdentifierNormalizer.normalize(
            payment.mandate_ref.member.iban
        )

        remittance_information = cls._append_element(
            credit_transfer_transaction_info, "RmtInf"
        )
        unstructured = cls._append_element(remittance_information, "Ustrd")
        unstructured.text = cls.sanitize_text(
            PaymentExportIntendedUseBuilder.build_intended_use(
                payment=payment,
                is_contracts=False,
                cache=cache,
                is_payout=True,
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
        requested_execution_date_date.text = cls._format_date(reference_date)

        debtor = cls._append_element(payments_container, "Dbtr")
        debtor_name = cls._append_element(debtor, "Nm")
        debtor_name.text = cls.sanitize_name(
            get_parameter_value(key=ParameterKeys.SITE_NAME, cache=cache)
        )

        debtor_account = cls._append_element(payments_container, "DbtrAcct")
        debtor_account_id = cls._append_element(debtor_account, "Id")
        debtor_iban = cls._append_element(debtor_account_id, "IBAN")
        debtor_iban.text = AccountIdentifierNormalizer.normalize(
            get_parameter_value(
                key=ParameterKeys.PAYMENT_ORGANISATION_IBAN, cache=cache
            )
        )

        if len(debtor_iban.text) == 0:
            raise Pain001XmlGlobalException(
                "Der Parameter 'IBAN der Organisation' muss in der Konfig gesetzt werden"
            )

        debtor_agent = cls._append_element(payments_container, "DbtrAgt")
        financial_institution_id_container = cls._append_element(
            debtor_agent, "FinInstnId"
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

        charge_bearer = cls._append_element(payments_container, "ChrgBr")
        charge_bearer.text = "SLEV"

    @classmethod
    def _get_control_sum(cls, payments: list[Payment]):
        control_sum = sum(
            [abs(payment.amount) for payment in payments], start=Decimal(0)
        )
        return cls._format_currency(control_sum)
