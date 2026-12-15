import datetime
from decimal import Decimal

from django.core.exceptions import ObjectDoesNotExist

from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.coop_share_purchase_handler import CoopSharePurchaseHandler
from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.services.payment_due_date_calculator import PaymentDueDateCalculator
from tapir.payments.services.mandate_reference_provider import MandateReferenceProvider
from tapir.payments.services.payment_transaction_deleter import (
    PaymentTransactionDeleter,
)
from tapir.utils.config import (
    MEMBER_IMPORT_STATUS_SKIPPED,
    MEMBER_IMPORT_STATUS_CREATED,
    MEMBER_IMPORT_STATUS_UPDATED,
)
from tapir.utils.exceptions import TapirDataImportException
from tapir.log.util import freeze_for_log
from tapir.utils.models import (
    CoopSharesImportedLogEntry,
    CoopSharesImportUpdatedLogEntry,
)
from tapir.utils.services.data_import_utils import DataImportUtils
from tapir.wirgarten.models import (
    Member,
    CoopShareTransaction,
    Payment,
    PaymentTransaction,
    TransferCoopSharesLogEntry,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_today


class ShareImporter:
    @classmethod
    def delete_all(cls) -> None:
        Payment.objects.filter(type=PAYMENT_TYPE_COOP_SHARES).delete()
        PaymentTransactionDeleter.delete_with_files(
            transactions=PaymentTransaction.objects.filter(
                type=PAYMENT_TYPE_COOP_SHARES
            )
        )
        TransferCoopSharesLogEntry.objects.all().delete()
        CoopSharesImportedLogEntry.objects.all().delete()
        CoopSharesImportUpdatedLogEntry.objects.all().delete()
        CoopShareTransaction.objects.all().delete()

    @classmethod
    def import_shares_single_member(cls, row: dict[str, str], update_existing: bool):
        if DataImportUtils.is_row_empty(row):
            return None

        # {'Mitgliedsnummer': '1', 'Bewegungsart (Z,Ü,K)': 'Z', 'Datum': '2017-03-10', 'Anzahl Anteile': '2', 'Wert Anteile': '100', 'Übertragungspartner': '', 'Wirkung Kündigung': ''}

        number_of_shares = DataImportUtils.safe_int(row.get("Anzahl Anteile"))
        transfer_member = None
        transaction_valid_at = DataImportUtils.to_date(row.get("Datum"))
        cache = {}
        member_no = DataImportUtils.parse_member_number(
            value=row.get("Mitgliedsnummer"), cache=cache
        )

        try:
            member = Member.objects.get(member_no=member_no)
        except ObjectDoesNotExist:
            raise TapirDataImportException(
                f"Database Error: Member with number {member_no} not found"
            )

        if DataImportUtils.normalize_cell(row.get("Übertragungspartner")) != "":
            try:
                transfer_member = Member.objects.get(
                    member_no=DataImportUtils.parse_member_number(
                        value=row.get("Übertragungspartner"), cache=cache
                    )
                )
            except ObjectDoesNotExist:
                raise TapirDataImportException("Transfer Member not found!")

        transaction_type, transaction_valid_at = cls.get_share_transaction_type(
            number_of_shares=number_of_shares,
            row=row,
            transaction_valid_at=transaction_valid_at,
        )

        existing_transaction = CoopShareTransaction.objects.filter(
            member=member,
            transaction_type=transaction_type,
            valid_at=transaction_valid_at,
            transfer_member=transfer_member,
        ).first()

        if existing_transaction:
            if not update_existing:
                return MEMBER_IMPORT_STATUS_SKIPPED

            return cls.update_existing_transaction(
                existing_transaction=existing_transaction,
                number_of_shares=number_of_shares,
                valid_date=transaction_valid_at,
            )

        transaction = CoopShareTransaction.objects.create(
            member_id=member.id,
            transaction_type=transaction_type,
            valid_at=transaction_valid_at,
            quantity=number_of_shares,
            share_price=get_parameter_value(
                key=ParameterKeys.COOP_SHARE_PRICE, cache={}
            ),
            transfer_member=transfer_member,
            mandate_ref=MandateReferenceProvider.get_or_create_mandate_reference(
                member, cache={}
            ),
        )

        if transaction.transaction_type in [
            CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            CoopShareTransaction.CoopShareTransactionType.TRANSFER_IN,
        ] and transaction_valid_at <= get_today(cache={}):
            member.has_received_membership_started_mail = True
            member.save()

        cls.create_or_update_payment_if_necessary(transaction)

        CoopSharesImportedLogEntry().populate(
            model=transaction, actor=None, user=member
        ).save()

        return MEMBER_IMPORT_STATUS_CREATED

    @classmethod
    def get_share_transaction_type(
        cls,
        number_of_shares: int,
        row: dict[str, str],
        transaction_valid_at: datetime.date,
    ) -> tuple[CoopShareTransaction.CoopShareTransactionType, datetime.date]:
        transaction_type_key = DataImportUtils.normalize_cell(
            row.get("Bewegungsart (Z,Ü,K)")
        )

        match transaction_type_key:
            case "Z":
                return (
                    CoopShareTransaction.CoopShareTransactionType.PURCHASE,
                    transaction_valid_at,
                )
            case "Ü":
                if number_of_shares > 0:
                    transaction_type = (
                        CoopShareTransaction.CoopShareTransactionType.TRANSFER_IN
                    )
                else:
                    transaction_type = (
                        CoopShareTransaction.CoopShareTransactionType.TRANSFER_OUT
                    )
                return transaction_type, transaction_valid_at
            case "K":
                transaction_type = (
                    CoopShareTransaction.CoopShareTransactionType.CANCELLATION
                )
                transaction_valid_at = DataImportUtils.to_date(
                    row.get("Wirkung Kündigung")
                )
                return transaction_type, transaction_valid_at
            case _:
                raise ValueError(f"Unknown transaction type: '{transaction_type_key}'")

    @classmethod
    def update_existing_transaction(
        cls,
        existing_transaction: CoopShareTransaction,
        number_of_shares: int,
        valid_date: datetime.date,
    ) -> str:
        is_updated = False
        transaction_before = freeze_for_log(existing_transaction)

        if DataImportUtils.update_if_diff(
            existing_transaction, "quantity", number_of_shares
        ):
            is_updated = True
        if DataImportUtils.update_if_diff(existing_transaction, "valid_at", valid_date):
            is_updated = True
        mandate_ref = MandateReferenceProvider.get_or_create_mandate_reference(
            existing_transaction.member, cache={}
        )
        if DataImportUtils.update_if_diff(
            existing_transaction, "mandate_ref", mandate_ref
        ):
            is_updated = True

        share_price = Decimal(
            get_parameter_value(key=ParameterKeys.COOP_SHARE_PRICE, cache={})
        )
        if DataImportUtils.update_if_diff(
            existing_transaction, "share_price", share_price
        ):
            is_updated = True

        if cls.create_or_update_payment_if_necessary(existing_transaction):
            is_updated = True

        if not is_updated:
            return MEMBER_IMPORT_STATUS_SKIPPED

        try:
            existing_transaction.save()
        except Exception as e:
            raise TapirDataImportException(
                f"Error updating share transaction (member: {existing_transaction.member}): {e}"
            )

        CoopSharesImportUpdatedLogEntry().populate(
            old_frozen=transaction_before,
            new_model=existing_transaction,
            actor=None,
            user=existing_transaction.member,
        ).save()
        return MEMBER_IMPORT_STATUS_UPDATED

    @classmethod
    def create_or_update_payment_if_necessary(cls, transaction: CoopShareTransaction):
        if (
            transaction.transaction_type
            != CoopShareTransaction.CoopShareTransactionType.PURCHASE
        ):
            return False

        should_have_a_payment = transaction.valid_at >= get_today()

        payment = transaction.payments.first()

        if not should_have_a_payment:
            if payment is None:
                return False

            payment.delete()
            return True

        if payment is None:
            CoopSharePurchaseHandler.create_payment(
                coop_share_transaction=transaction, cache={}
            )
            return True

        updated = False

        due_date = PaymentDueDateCalculator.get_first_due_date_on_or_after(
            earliest_date=transaction.valid_at, cache={}
        )
        if DataImportUtils.update_if_diff(payment, "due_date", due_date):
            updated = True

        amount = transaction.share_price * transaction.quantity
        if DataImportUtils.update_if_diff(payment, "amount", amount):
            updated = True

        return updated
