import datetime

from django.db import IntegrityError, transaction

from tapir.configuration.parameter import get_parameter_value
from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
)
from tapir.invoice.models import InvoiceNumberSequence
from tapir.invoice.services.invoice_number_pattern_validator import (
    InvoiceNumberPatternValidator,
)
from tapir.wirgarten.parameter_keys import ParameterKeys


class InvoiceNumberService:
    """
    Assigns the document numbers from a pattern: ``INVOICE_NUMBER_PREFIX`` for invoices and
    ``INVOICE_CREDIT_NOTE_NUMBER_PREFIX`` for credit notes.

    The pattern is read whenever a number is assigned; numbers that are already stored on a document
    never change. The counter lives in one :class:`InvoiceNumberSequence` row per year and document
    type and is reserved with a row lock, so two parallel runs cannot produce the same number.
    Removing ``{YEAR}`` from the pattern while ``INVOICE_NUMBER_RESET_YEARLY`` is on makes numbers
    repeat in the following year; the unique constraint on ``Invoice.number`` catches that.
    """

    @classmethod
    def _invoice_number_token(cls) -> str:
        return InvoiceNumberPatternValidator.get_token_with_braces(
            InvoiceNumberPatternValidator.TOKEN_INVOICE_NUMBER
        )

    @staticmethod
    def _get_pattern_key(document_type: str) -> str:
        if document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE:
            return ParameterKeys.INVOICE_CREDIT_NOTE_NUMBER_PREFIX
        return ParameterKeys.INVOICE_NUMBER_PREFIX

    @classmethod
    def _validate_pattern(cls, pattern: str):
        if cls._invoice_number_token() not in pattern:
            raise TapirImproperlyConfigured(
                f"The invoice number pattern {pattern!r} must contain "
                f"{cls._invoice_number_token()}."
            )

    @classmethod
    def build_formatted_number(
        cls,
        pattern: str,
        document_date: datetime.date,
        counter: int,
        zero_pad_length: int,
    ) -> str:
        cls._validate_pattern(pattern)

        values = {
            InvoiceNumberPatternValidator.TOKEN_YEAR: f"{document_date.year:04d}",
            InvoiceNumberPatternValidator.TOKEN_MONTH: f"{document_date.month:02d}",
            InvoiceNumberPatternValidator.TOKEN_DAY: f"{document_date.day:02d}",
            InvoiceNumberPatternValidator.TOKEN_INVOICE_NUMBER: (
                f"{counter:0{zero_pad_length}d}"
            ),
        }
        try:
            return pattern.format(**values)
        except (AttributeError, KeyError, IndexError, ValueError) as error:
            raise TapirImproperlyConfigured(
                f"The invoice number pattern {pattern!r} cannot be rendered."
            ) from error

    @classmethod
    def get_next_number(
        cls,
        document_date: datetime.date,
        cache: dict,
        document_type: str = INVOICE_DOCUMENT_TYPE_INVOICE,
    ) -> str:
        pattern = get_parameter_value(
            key=cls._get_pattern_key(document_type=document_type), cache=cache
        )
        cls._validate_pattern(pattern)
        zero_pad_length = get_parameter_value(
            key=ParameterKeys.INVOICE_NUMBER_ZERO_PAD_LENGTH, cache=cache
        )
        year = document_date.year
        cls._get_or_create_sequence(year=year, document_type=document_type, cache=cache)

        with transaction.atomic():
            sequence = InvoiceNumberSequence.objects.select_for_update().get(
                year=year, document_type=document_type
            )
            counter = sequence.next_value
            sequence.next_value = counter + 1
            sequence.save(update_fields=["next_value"])

        return cls.build_formatted_number(
            pattern=pattern,
            document_date=document_date,
            counter=counter,
            zero_pad_length=zero_pad_length,
        )

    @classmethod
    def _get_or_create_sequence(
        cls, year: int, document_type: str, cache: dict
    ) -> InvoiceNumberSequence:
        sequence = InvoiceNumberSequence.objects.filter(
            year=year, document_type=document_type
        ).first()
        if sequence is not None:
            return sequence

        start_value = get_parameter_value(
            key=ParameterKeys.INVOICE_NUMBER_START_VALUE, cache=cache
        )

        try:
            with transaction.atomic():
                return InvoiceNumberSequence.objects.create(
                    year=year,
                    document_type=document_type,
                    next_value=cls._build_initial_next_value(
                        year=year,
                        document_type=document_type,
                        start_value=start_value,
                        cache=cache,
                    ),
                )
        except IntegrityError:
            # Another process created the sequence for this year and type in the meantime.
            return InvoiceNumberSequence.objects.get(
                year=year, document_type=document_type
            )

    @classmethod
    def _build_initial_next_value(
        cls, year: int, document_type: str, start_value: int, cache: dict
    ) -> int:
        if get_parameter_value(
            key=ParameterKeys.INVOICE_NUMBER_RESET_YEARLY, cache=cache
        ):
            return start_value

        previous_sequence = (
            InvoiceNumberSequence.objects.filter(
                year__lt=year, document_type=document_type
            )
            .order_by("-year")
            .first()
        )
        if previous_sequence is None:
            return start_value

        return max(start_value, previous_sequence.next_value)
