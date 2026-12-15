from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import DecimalValidator
from django.db import transaction

from tapir.associations.models import (
    AssociationDepositTransaction,
    AssociationMembership,
    AssociationMembershipUpdatedLogEntry,
)
from tapir.log.models import TextLogEntry
from tapir.log.util import freeze_for_log
from tapir.payments.config import PAYMENT_TYPE_ASSOCIATION_DEPOSIT
from tapir.payments.services.payment_transaction_deleter import (
    PaymentTransactionDeleter,
)
from tapir.utils.config import MEMBER_IMPORT_STATUS_CREATED
from tapir.utils.exceptions import TapirDataImportException
from tapir.utils.services.data_import_utils import DataImportUtils
from tapir.wirgarten.models import Member, Payment, PaymentTransaction
from tapir.wirgarten.utils import (
    format_currency,
    get_now,
    get_today,
    legal_status_is_association,
)


class AssociationDepositImporter:
    @classmethod
    @transaction.atomic
    def import_deposit(cls, row: dict, cache: dict) -> str | None:
        cls._validate_columns(row=row)
        row = {column: value for column, value in row.items() if column}
        if DataImportUtils.is_row_empty(row):
            return None
        if not legal_status_is_association(cache=cache):
            raise TapirDataImportException(
                "Vereinseinlagen können nur für Vereine importiert werden."
            )
        member_number = DataImportUtils.parse_member_number(
            value=row.get("Nr"), cache=cache
        )
        if member_number is None:
            raise TapirDataImportException("Eine Mitgliedsnummer ist erforderlich.")
        status = DataImportUtils.normalize_cell(row.get("Einlage Status"))
        received, outstanding = cls._parse_amounts(row=row, status=status)
        try:
            member = Member.objects.get(member_no=member_number)
        except Member.DoesNotExist as error:
            raise TapirDataImportException(
                f"Kein Mitglied mit der Mitgliedsnummer {member_number} gefunden."
            ) from error
        membership = (
            AssociationMembership.objects.filter(
                member=member, start_date__lte=get_today(cache=cache)
            )
            .order_by("start_date")
            .last()
        )
        if membership is None:
            raise TapirDataImportException(
                "Für das Mitglied liegt keine Vereinsmitgliedschaft vor."
            )
        if AssociationDepositTransaction.objects.filter(member=member).exists() or (
            AssociationMembership.objects.filter(
                member=member, deposit_agreement_requested_at__isnull=False
            ).exists()
        ):
            raise TapirDataImportException(
                "Für dieses Mitglied bestehen bereits Einlagenbuchungen oder eine offene Vereinbarung. "
                "Der Einlagenimport unterstützt nur die Erstübernahme."
            )
        if status == "offen":
            previous = freeze_for_log(membership)
            membership.deposit_agreement_requested_at = get_now(cache=cache)
            membership.save(update_fields=["deposit_agreement_requested_at"])
            AssociationMembershipUpdatedLogEntry().populate(
                old_frozen=previous, new_model=membership, actor=None, user=member
            ).save()
            return MEMBER_IMPORT_STATUS_CREATED

        for transaction_type, amount in (
            (AssociationDepositTransaction.Type.IMPORT, received),
            (AssociationDepositTransaction.Type.IMPORT_OUTSTANDING, outstanding),
        ):
            if amount:
                AssociationDepositTransaction.objects.create(
                    member=member,
                    transaction_type=transaction_type,
                    amount=amount,
                    valid_at=get_today(cache=cache),
                )
        TextLogEntry().populate(
            user=member,
            actor=None,
            text=f"Vereinseinlage importiert: erhalten {format_currency(received)} €, offen {format_currency(outstanding)} €.",
        ).save()
        return MEMBER_IMPORT_STATUS_CREATED

    @staticmethod
    def _validate_columns(row: dict) -> None:
        unnamed_cells = [
            cell
            for column, value in row.items()
            if not column
            for cell in (value if isinstance(value, list) else [value])
        ]
        if any(DataImportUtils.normalize_cell(cell) for cell in unnamed_cells):
            raise TapirDataImportException(
                "Die Zeile enthält Daten ohne Spaltenüberschrift."
            )
        unknown_columns = {column for column in row if column} - {
            "Nr",
            "Einlage Erhalten",
            "Einlage Offen",
            "Einlage Status",
        }
        if unknown_columns:
            raise TapirDataImportException(
                f"Unbekannte Spalten im Einlagenimport: {', '.join(sorted(unknown_columns))}."
            )

    @staticmethod
    def _parse_amounts(row: dict, status: str) -> tuple[Decimal, Decimal]:
        if status not in ("", "vereinbart", "offen"):
            raise TapirDataImportException(
                "Einlage Status muss vereinbart oder offen sein."
            )
        try:
            received = DataImportUtils.parse_amount(row=row, column="Einlage Erhalten")
            outstanding = DataImportUtils.parse_amount(row=row, column="Einlage Offen")
            DecimalValidator(max_digits=8, decimal_places=2)(received + outstanding)
        except ValidationError as error:
            raise TapirDataImportException(" ".join(error.messages)) from error
        if status == "offen" and (received or outstanding):
            raise TapirDataImportException(
                "Eine offene Vereinbarung darf keinen Einlagenbetrag enthalten."
            )
        if status != "offen" and received + outstanding <= 0:
            raise TapirDataImportException(
                "Ein erhaltener oder offener Betrag ist erforderlich."
            )
        return received, outstanding

    @staticmethod
    @transaction.atomic
    def delete_all() -> None:
        Payment.objects.filter(type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT).delete()
        PaymentTransactionDeleter.delete_with_files(
            transactions=PaymentTransaction.objects.filter(
                type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT
            )
        )
        AssociationDepositTransaction.objects.all().delete()
        AssociationMembership.objects.filter(
            deposit_agreement_requested_at__isnull=False
        ).update(deposit_agreement_requested_at=None)
