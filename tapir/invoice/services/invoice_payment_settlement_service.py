from dataclasses import dataclass, field
from decimal import Decimal

from django.db.models import Sum

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_STATUS_CANCELLED,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.payments.config import CREDIT_SOURCE_CANCELLATION
from tapir.payments.models import MemberCredit, MemberCreditCreatedLogEntry
from tapir.payments.services.credit_payout_service import CreditPayoutService
from tapir.wirgarten.models import Payment
from tapir.wirgarten.utils import format_date, get_today

SETTLEMENT_BLOCK_REASON_PAYMENT_SHARED = "invoice_payment_shared"
SETTLEMENT_BLOCK_REASON_PAYMENT_EXPORTED = "invoice_payment_exported"
SETTLEMENT_BLOCK_REASON_NEGATIVE_BALANCE = "invoice_payment_negative_balance"

ACTION_DELETE = "delete"
ACTION_REDUCE = "reduce"
ACTION_REFUND = "refund"


class InvoiceSettlementBlocked(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class PaymentSettlement:
    payment: Payment
    share: Decimal
    action: str
    new_amount: Decimal | None = None


@dataclass
class PaymentSettlementPlan:
    settlements: list[PaymentSettlement] = field(default_factory=list)
    refunded_item_ids: set[str] = field(default_factory=set)
    exported_payment_ids: set[str] = field(default_factory=set)
    refund_total: Decimal = Decimal("0.00")


class InvoicePaymentSettlementService:
    """Settles the payments behind a cancelled or deleted invoice.

    Unexported payments are deleted or reduced; exported/paid payments are left untouched and
    refunded through a ``MemberCredit`` with a negative "Auszahlung". Reissue never calls this
    service, so a corrected document keeps the same money flow.
    """

    @classmethod
    def get_block_reason(cls, invoice: Invoice, for_delete: bool) -> str | None:
        if invoice.document_type != INVOICE_DOCUMENT_TYPE_INVOICE:
            return None
        for payment in cls._get_linked_payments(invoice):
            if cls._is_shared(payment=payment, invoice=invoice):
                return SETTLEMENT_BLOCK_REASON_PAYMENT_SHARED
            if for_delete and cls._is_exported(payment):
                return SETTLEMENT_BLOCK_REASON_PAYMENT_EXPORTED
        return None

    @classmethod
    def build_plan(cls, invoice: Invoice, cache: dict) -> PaymentSettlementPlan:
        if invoice.document_type != INVOICE_DOCUMENT_TYPE_INVOICE:
            raise InvoiceSettlementBlocked("invoice_is_credit_note")

        shares = list(
            InvoiceItem.objects.filter(invoice=invoice, payment__isnull=False)
            .values("payment_id")
            .annotate(share=Sum("amount_gross"))
        )
        if len(shares) == 0:
            return PaymentSettlementPlan()

        payment_ids = [row["payment_id"] for row in shares]
        payments = {
            payment.id: payment
            for payment in Payment.objects.select_for_update().filter(
                id__in=payment_ids
            )
        }

        plan = PaymentSettlementPlan()
        for row in shares:
            share = row["share"] or Decimal(0)
            if share <= 0:
                continue
            payment = payments.get(row["payment_id"])
            if payment is None:
                continue
            cls._add_settlement_for_share(
                plan=plan, payment=payment, share=share, invoice=invoice
            )
        return plan

    @classmethod
    def _add_settlement_for_share(
        cls,
        plan: PaymentSettlementPlan,
        payment: Payment,
        share: Decimal,
        invoice: Invoice,
    ) -> None:
        if cls._is_shared(payment=payment, invoice=invoice):
            raise InvoiceSettlementBlocked(SETTLEMENT_BLOCK_REASON_PAYMENT_SHARED)
        if cls._is_exported(payment):
            plan.refund_total += share
            plan.exported_payment_ids.add(payment.id)
            plan.refunded_item_ids.update(
                InvoiceItem.objects.filter(
                    invoice=invoice, payment_id=payment.id
                ).values_list("id", flat=True)
            )
            plan.settlements.append(
                PaymentSettlement(payment=payment, share=share, action=ACTION_REFUND)
            )
            return
        new_amount = payment.amount - share
        if new_amount < 0:
            raise InvoiceSettlementBlocked(SETTLEMENT_BLOCK_REASON_NEGATIVE_BALANCE)
        plan.settlements.append(
            PaymentSettlement(
                payment=payment,
                share=share,
                action=(ACTION_DELETE if new_amount == 0 else ACTION_REDUCE),
                new_amount=new_amount,
            )
        )

    @classmethod
    def apply(cls, plan: PaymentSettlementPlan) -> None:
        for settlement in plan.settlements:
            if settlement.action == ACTION_DELETE:
                settlement.payment.delete()
            elif settlement.action == ACTION_REDUCE:
                settlement.payment.amount = settlement.new_amount
                settlement.payment.save(update_fields=["amount", "updated_at"])

    @classmethod
    def create_refund_credit(
        cls, invoice: Invoice, amount: Decimal, actor, cache: dict
    ) -> MemberCredit | None:
        if amount <= 0:
            return None

        reference = invoice.number or invoice.id
        credit = MemberCredit.objects.create(
            due_date=get_today(cache=cache),
            member=invoice.member,
            amount=amount,
            purpose=f"Storno Rechnung {reference}",
            comment=(
                f"Stornierung der Rechnung {reference} vom "
                f"{format_date(invoice.invoice_date)}"
            ),
            source=CREDIT_SOURCE_CANCELLATION,
        )
        MemberCreditCreatedLogEntry().populate(
            model=credit, user=invoice.member, actor=actor
        ).save()
        CreditPayoutService.create_payout(credit=credit, cache=cache)
        return credit

    @classmethod
    def _get_linked_payments(cls, invoice: Invoice) -> list[Payment]:
        return list(
            Payment.objects.filter(invoice_items__invoice=invoice)
            .select_related("mandate_ref")
            .distinct()
        )

    @classmethod
    def _is_exported(cls, payment: Payment) -> bool:
        return payment.transaction_id is not None or payment.status in (
            Payment.PaymentStatus.EXPORTED,
            Payment.PaymentStatus.PAID,
        )

    @classmethod
    def _is_shared(cls, payment: Payment, invoice: Invoice) -> bool:
        return (
            InvoiceItem.objects.filter(
                payment=payment,
                invoice__document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            )
            .exclude(invoice_id=invoice.id)
            .exclude(invoice__status=INVOICE_STATUS_CANCELLED)
            .exists()
        )
