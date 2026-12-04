import datetime
import logging
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Iterator

from dateutil.relativedelta import relativedelta
from django.db import IntegrityError, transaction
from django.db.models import Q

from tapir.configuration.parameter import get_parameter_value
from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.invoice.config import (
    INVOICE_FALLBACK_TAX_RATE_PERCENT,
    INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP,
    INVOICE_ITEM_KIND_COOP_SHARES,
    INVOICE_ITEM_KIND_DELIVERY_CHARGE,
    INVOICE_ITEM_KIND_PRODUCT,
    INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION,
    INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP,
    INVOICE_PURPOSE_COOP_SHARES,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_CREATED,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_item_description import format_item_description
from tapir.invoice.services.invoice_item_quantity import (
    get_quantity,
    get_unit_price_net,
)
from tapir.invoice.services.invoice_log_service import InvoiceLogService
from tapir.invoice.services.invoice_number_service import InvoiceNumberService
from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.payments.services.month_payment_builder_association_membership import (
    MonthPaymentBuilderAssociationMembership,
)
from tapir.payments.services.month_payment_builder_delivery_charges import (
    MonthPaymentBuilderDeliveryCharges,
)
from tapir.payments.services.month_payment_builder_solidarity_contributions import (
    MonthPaymentBuilderSolidarityContributions,
)
from tapir.products.services.tax_rate_service import TaxRateService
from tapir.utils.services.date_range_overlap_checker import DateRangeOverlapChecker
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_last_day_of_month
from tapir.wirgarten.models import Member, Payment, ProductType
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import format_date, get_today

logger = logging.getLogger(__name__)

PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP = (
    MonthPaymentBuilderAssociationMembership.PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP
)
PAYMENT_TYPE_DELIVERY_CHARGE = (
    MonthPaymentBuilderDeliveryCharges.PAYMENT_TYPE_DELIVERY_CHARGE
)
PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION = (
    MonthPaymentBuilderSolidarityContributions.PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION
)

# Coop shares are a one-time capital contribution and always get their own invoice. Every other
# payment type is a contract payment: the payments of the subscriptions use the NAME of the product
# type as their type, so that set of types is open ended and cannot be enumerated. The association
# membership fee is billed with the contracts unless the parameter puts it on its own invoice.
COOP_SHARES_PAYMENT_TYPES = (PAYMENT_TYPE_COOP_SHARES,)

ITEM_KIND_BY_SOURCE = {
    PAYMENT_TYPE_COOP_SHARES: INVOICE_ITEM_KIND_COOP_SHARES,
    PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP: INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP,
    PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION: INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION,
    PAYMENT_TYPE_DELIVERY_CHARGE: INVOICE_ITEM_KIND_DELIVERY_CHARGE,
}

LABEL_BY_SOURCE = {
    PAYMENT_TYPE_COOP_SHARES: "Genossenschaftsanteile",
    PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP: "Vereinsmitgliedschaft",
    PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION: "Solidarbeitrag",
    PAYMENT_TYPE_DELIVERY_CHARGE: "Lieferzuschlag",
}

# Positions that have no product type by design, their tax rate is always the fallback.
SOURCES_WITHOUT_PRODUCT_TYPE = (
    PAYMENT_TYPE_COOP_SHARES,
    PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP,
)

MAX_LENGTH_OF_ITEM_DESCRIPTION = 256
TWO_PLACES = Decimal("0.01")


@dataclass(frozen=True)
class InvoicePeriod:
    start: datetime.date
    end: datetime.date


@dataclass
class InvoiceBatchResult:
    created_invoices: list[Invoice] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class InvoiceBuilder:
    """
    Builds the invoices of the members from the payments that already exist.

    The builder is a read-only consumer of ``Payment``: it never creates, changes or deletes a
    payment, and it does not look at ``Payment.status`` or ``Payment.transaction``, so the SEPA
    export is neither influenced nor required. Everything an invoice needs is copied into its
    ``InvoiceItem`` rows (description, tax rate, amounts), the link to the payment is informational
    only. That is what keeps an invoice stable when the payments are rebuilt
    (``SubscriptionPaymentsRebuilder``, ``rebuild_payment_history``).

    Invoices:
    - One invoice per member, purpose and invoice period. The purposes are ``product_contracts``
      (subscriptions, solidarity contribution, delivery charge and - unless the parameter bills it
      separately - the association membership fee), ``association_membership`` (only used while that
      parameter is on) and ``coop_shares`` (a one-time capital contribution, always its own
      invoice).
    - Every purpose uses the payment rhythm period of the member (monthly: one month, otherwise the
      whole rhythm period, clipped to the growing period).
    - A payment belongs to the period in which its ``subscription_payment_range_start`` lies
      (the ``due_date`` for payments without a range, e.g. coop shares). That way every payment
      lands on exactly one invoice.
    - Invoices can only be built from payments that are already stored. The payments of a
      rhythm period are created in the first month of that period
      (``create_payments_for_this_month``), so an invoice cannot be created before that month.
    - A rhythm that only starts in the middle of a period (a new member's first rhythm, the default
      rhythm before it) is clipped to its ``valid_from``, so the invoice periods tile the timeline
      instead of overlapping. A payment that an invoice already bills is never billed a second time.
    - A payment that appears after the invoice of its period was created is NOT added:
      the existing invoice is left untouched. Updating an invoice is a separate operation.

    Amounts:
    - ``amount_gross`` is exactly the amount of the payment, so the total of an invoice equals
      what is debited. The net amount is derived from it with the tax rate (``TaxRate`` only
      describes the VAT contained in the gross price).
    - ``quantity`` is the number of months a recurring position bills: the months its payment
      range covers, a partially covered month counting by its days. One-off positions (coop shares,
      membership fee, delivery charge, credits) keep 1. The unit price is derived from the amount
      (``amount_net / quantity``), so the quantity can never change what an invoice bills; the
      rounded unit price can differ from the exact quotient by a few cents.

    Tax rate (``tax_rate`` is in percent, ``TaxRate.tax_rate`` is a fraction, 0.07 = 7 %):
    - Payments of a subscription have the NAME of the product type as type: the rate is the one of
      that product type at the start of the range.
    - Solidarity contribution, delivery charge and unknown types have no product type of their own:
      the rate is the one of the product types of the subscriptions of the member that overlap the
      period, if all of them agree. If there is none or they disagree, the fallback
      ``INVOICE_FALLBACK_TAX_RATE_PERCENT`` is used and a warning is logged.
    - Coop shares and association memberships have no product type at all and always use the
      fallback. KNOWN GAP: the real tax treatment of these positions, and of positions that
      mix tax rates, has to be agreed with the tax advisor.
    - A stored rate outside of 0..1 is rejected (``TapirImproperlyConfigured``) instead of
      printing a wrong rate on an invoice.
    """

    TAX_RATE_FALLBACK_NOTICES_CACHE_KEY = "invoice_tax_rate_fallback_notices"

    @classmethod
    def _add_tax_rate_fallback_notice(
        cls, cache: dict, source: str, product_type_count: int
    ) -> None:
        """
        Count a fallback instead of logging it straight away.

        The same notice would otherwise appear once per member and per period - for a demo data set
        that is hundreds of lines, and the one thing that matters (for which source the tax rate is
        not unambiguous) drowns in it.
        """
        notices = cache.setdefault(cls.TAX_RATE_FALLBACK_NOTICES_CACHE_KEY, {})
        key = (source, product_type_count)
        notices[key] = notices.get(key, 0) + 1

    @classmethod
    def _log_tax_rate_fallback_notices(cls, cache: dict) -> None:
        notices = cache.pop(cls.TAX_RATE_FALLBACK_NOTICES_CACHE_KEY, {})
        for (source, product_type_count), count in sorted(notices.items()):
            logger.warning(
                "No unique tax rate for '%s' (%s product types): %s positions use the fallback "
                "of %s %%.",
                source,
                product_type_count,
                count,
                INVOICE_FALLBACK_TAX_RATE_PERCENT,
            )

    @classmethod
    def build_invoices_for_period(
        cls,
        period_start: datetime.date,
        period_end: datetime.date,
        cache: dict,
        invoice_date: datetime.date | None = None,
    ) -> InvoiceBatchResult:
        """
        Builds the missing invoices of all members whose invoice periods overlap the given
        range. Safe to run repeatedly: existing invoices are left alone and consume no number.
        A member whose data is invalid is reported in ``errors`` and does not stop the others.

        Without an ``invoice_date`` every invoice is dated to the start of the period it bills
        (see ``get_invoice_date``): a backfill and the demo data build past periods, and an
        invoice for January must not be dated November.
        """
        result = InvoiceBatchResult()
        for member in cls._get_members_with_billable_rows(
            period_start=period_start, period_end=period_end
        ):
            try:
                result.created_invoices.extend(
                    cls.build_invoices_for_member(
                        member=member,
                        period_start=period_start,
                        period_end=period_end,
                        cache=cache,
                        invoice_date=invoice_date,
                    )
                )
            except TapirImproperlyConfigured as error:
                logger.exception("Could not build the invoices of member %s", member.id)
                result.errors.append(f"{member}: {error}")
        cls._log_tax_rate_fallback_notices(cache=cache)
        return result

    @classmethod
    def build_invoices_for_member(
        cls,
        member: Member,
        period_start: datetime.date,
        period_end: datetime.date,
        cache: dict,
        invoice_date: datetime.date | None = None,
    ) -> list[Invoice]:
        """
        Builds the missing invoices of one member for all invoice periods that overlap the
        given range. Returns only the invoices that were newly created. Each invoice is dated to
        the start of its own period unless a concrete ``invoice_date`` is given.
        """
        created_invoices: list[Invoice] = []
        # The period end belongs to the key as well: a rhythm that only starts in the middle of a
        # growing period can map two reference months to periods with the same start but different
        # ends, and the shorter one must not swallow the longer one.
        handled_periods: set[tuple[str, datetime.date, datetime.date]] = set()
        for purpose in cls.get_purposes(cache=cache):
            for first_of_month in cls._get_first_days_of_months(
                range_start=period_start, range_end=period_end
            ):
                period = cls.get_invoice_period(
                    member=member,
                    reference_date=first_of_month,
                    cache=cache,
                )
                if period.start > period.end:
                    continue
                period_key = (purpose, period.start, period.end)
                if period_key in handled_periods:
                    continue
                handled_periods.add(period_key)

                invoice, created = cls.build_invoice(
                    member=member,
                    purpose=purpose,
                    period=period,
                    invoice_date=(
                        invoice_date or cls.get_invoice_date(period=period, cache=cache)
                    ),
                    cache=cache,
                )
                if created:
                    created_invoices.append(invoice)
        return created_invoices

    @classmethod
    def build_invoice(
        cls,
        member: Member,
        purpose: str,
        period: InvoicePeriod,
        invoice_date: datetime.date,
        cache: dict,
    ) -> tuple[Invoice | None, bool]:
        """
        Returns ``(invoice, created)``. If an invoice for the member, the period and the purpose
        exists, it is returned untouched with ``created=False`` and no number is used. If there is
        nothing to bill, ``(None, False)`` is returned.
        """
        existing_invoice = cls._get_existing_document(
            member=member,
            purpose=purpose,
            period_start=period.start,
        )
        if existing_invoice is not None:
            return existing_invoice, False

        items = cls._build_items(
            member=member, purpose=purpose, period=period, cache=cache
        )
        if len(items) == 0:
            return None, False

        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=period.start, cache=cache
        )
        payment_term_days = get_parameter_value(
            key=ParameterKeys.INVOICE_PAYMENT_TERM_DAYS, cache=cache
        )
        due_date = invoice_date + datetime.timedelta(days=payment_term_days)

        try:
            with transaction.atomic():
                # The document is created first: the unique constraint then rejects a duplicate
                # (e.g. from a parallel run) before a number is taken. The number and the items
                # are written in the same transaction, so a failure leaves no gap behind.
                invoice = Invoice.objects.create(
                    member=member,
                    growing_period=growing_period,
                    purpose=purpose,
                    period_start=period.start,
                    period_end=period.end,
                    invoice_date=invoice_date,
                    due_date=due_date,
                )
                invoice.number = InvoiceNumberService.get_next_number(
                    document_date=invoice_date, cache=cache
                )
                invoice.status = INVOICE_STATUS_CREATED
                invoice.save(update_fields=["number", "status", "updated_at"])

                for item in items:
                    item.invoice = invoice
                InvoiceItem.objects.bulk_create(items)
                InvoiceLogService.log_created(invoice=invoice)
        except IntegrityError:
            existing_invoice = cls._get_existing_document(
                member=member,
                purpose=purpose,
                period_start=period.start,
            )
            if existing_invoice is None:
                raise
            return existing_invoice, False

        return invoice, True

    @classmethod
    def get_invoice_date(cls, period: InvoicePeriod, cache: dict) -> datetime.date:
        """The date an invoice is issued: the start of the period it bills, never later than today.

        The regular run happens at the start of a period - the payments of a period exist from
        then - so the period start and "today" are the same day and nothing changes for the
        nightly job. A backfill (``invoices create``) and the demo data build past periods too:
        there the invoice has to carry the date of the period it bills, and its payment term has
        to run from that date, so that an invoice for January is neither issued nor due in
        November. The number uses that date as well: its year, month and day come from the invoice
        date. A period that has not started yet (a payment in advance) keeps today.
        """
        return min(get_today(cache=cache), period.start)

    @classmethod
    def get_invoice_period(
        cls,
        member: Member,
        reference_date: datetime.date,
        cache: dict,
    ) -> InvoicePeriod:
        """
        The invoice period that contains the reference date.

        Contracts, coop shares and the association membership use the payment rhythm period of the
        member.

        The rhythm period is clipped to the window in which the rhythm is in effect: a rhythm that
        only starts in the middle of a period (a new member's first rhythm, the default rhythm before
        it) would otherwise produce a period that overlaps the invoices of the rhythm around it. The
        clipped periods tile the timeline, so every payment anchor lands in exactly one of them and
        the document identity (member, period start, purpose) stays unique.
        """
        rhythm = MemberPaymentRhythmService.get_member_payment_rhythm(
            member=member, reference_date=reference_date, cache=cache
        )
        start = MemberPaymentRhythmService.get_first_day_of_rhythm_period(
            rhythm=rhythm, reference_date=reference_date, cache=cache
        )
        end = MemberPaymentRhythmService.get_last_day_of_rhythm_period(
            rhythm=rhythm, reference_date=reference_date, cache=cache
        )
        rhythm_at_date = TapirCache.get_member_payment_rhythm_object(
            member=member, reference_date=reference_date, cache=cache
        )
        if rhythm_at_date is not None:
            start = max(start, rhythm_at_date.valid_from)
        for later_rhythm in TapirCache.get_payment_rhythms_objects_by_member(
            cache=cache
        ).get(member, []):
            if later_rhythm.valid_from > reference_date:
                end = min(end, later_rhythm.valid_from - datetime.timedelta(days=1))
                break
        return InvoicePeriod(start=start, end=end)

    @classmethod
    def get_purposes(cls, cache: dict) -> list[str]:
        """The purposes that get an invoice, in the order they are built.

        The association membership is its own purpose only while the parameter asks for it;
        otherwise it is billed with the product contracts. Coop shares always are.
        """
        purposes = [INVOICE_PURPOSE_PRODUCT_CONTRACTS]
        if get_parameter_value(
            key=ParameterKeys.INVOICE_ASSOCIATION_MEMBERSHIP_SEPARATE_INVOICE,
            cache=cache,
        ):
            purposes.append(INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP)
        purposes.append(INVOICE_PURPOSE_COOP_SHARES)
        return purposes

    @classmethod
    def _get_existing_document(
        cls,
        member: Member,
        purpose: str,
        period_start: datetime.date,
    ) -> Invoice | None:
        # The start is the identity (see the model's unique constraint). The periods tile the
        # timeline because ``get_invoice_period`` clips them to the rhythm's validity window, so a
        # document with the same start is the document of this period.
        return Invoice.objects.filter(
            member=member,
            purpose=purpose,
            period_start=period_start,
        ).first()

    @classmethod
    def _get_first_days_of_months(
        cls, range_start: datetime.date, range_end: datetime.date
    ) -> Iterator[datetime.date]:
        first_of_month = range_start.replace(day=1)
        while first_of_month <= range_end:
            yield first_of_month
            first_of_month += relativedelta(months=1)

    @classmethod
    def _build_anchor_filter(
        cls, range_start: datetime.date, range_end: datetime.date
    ) -> Q:
        in_range = Q(subscription_payment_range_start__range=(range_start, range_end))
        without_range = Q(
            subscription_payment_range_start__isnull=True,
            due_date__range=(range_start, range_end),
        )
        return in_range | without_range

    @classmethod
    def _get_members_with_billable_rows(
        cls, period_start: datetime.date, period_end: datetime.date
    ) -> list[Member]:
        # An invoice period is at most as long as the longest payment rhythm, so every payment of
        # a period that overlaps the range lies at most that far away from the range.
        margin = relativedelta(
            months=MemberPaymentRhythmService.get_number_of_months_paid_in_advance(
                rhythm=MemberPaymentRhythm.Rhythm.YEARLY
            )
        )
        first_of_range = period_start.replace(day=1)
        last_of_range = get_last_day_of_month(period_end)

        member_ids = set(
            Payment.objects.filter(
                cls._build_anchor_filter(
                    range_start=first_of_range - margin,
                    range_end=last_of_range + margin,
                )
            ).values_list("mandate_ref__member_id", flat=True)
        )
        return list(
            Member.objects.filter(id__in=member_ids).order_by(
                "member_no", "last_name", "first_name", "id"
            )
        )

    @classmethod
    def _build_items(
        cls, member: Member, purpose: str, period: InvoicePeriod, cache: dict
    ) -> list[InvoiceItem]:
        return cls._build_items_for_payments(
            member=member, purpose=purpose, period=period, cache=cache
        )

    @classmethod
    def _build_items_for_payments(
        cls, member: Member, purpose: str, period: InvoicePeriod, cache: dict
    ) -> list[InvoiceItem]:
        return cls.build_items_for_payments(
            member=member,
            purpose=purpose,
            period=period,
            cache=cache,
            only_uninvoiced=True,
        )

    @classmethod
    def build_items_for_payments(
        cls,
        member: Member,
        purpose: str,
        period: InvoicePeriod,
        cache: dict,
        only_uninvoiced: bool = False,
    ) -> list[InvoiceItem]:
        """The positions of the payments that belong on this invoice period.

        ``only_uninvoiced`` skips payments that an existing invoice already bills, so overlapping
        invoice periods (a rhythm that starts in the middle of a growing period) cannot bill a
        payment twice.
        """
        payments = cls.get_payments_for_period(
            member=member,
            purpose=purpose,
            period=period,
            cache=cache,
            only_uninvoiced=only_uninvoiced,
        )
        items = []
        for payment in payments:
            items.append(
                cls._build_item_for_payment(
                    payment=payment,
                    member=member,
                    cache=cache,
                )
            )
        return items

    @classmethod
    def get_payments_for_period(
        cls,
        member: Member,
        purpose: str,
        period: InvoicePeriod,
        cache: dict,
        only_uninvoiced: bool = False,
    ) -> list[Payment]:
        """The payments whose anchor date lies in the period, split by purpose.

        ``only_uninvoiced`` leaves out the payments that an invoice item already bills, so a period
        that overlaps an existing invoice cannot bill the same payment a second time.
        """
        queryset = Payment.objects.filter(
            cls._build_anchor_filter(range_start=period.start, range_end=period.end),
            mandate_ref__member=member,
        )
        if only_uninvoiced:
            queryset = queryset.exclude(invoice_items__isnull=False)
        payments = list(
            queryset.select_related("pickup_location").order_by(
                "subscription_payment_range_start", "due_date", "type", "id"
            )
        )
        if purpose == INVOICE_PURPOSE_COOP_SHARES:
            return [
                payment
                for payment in payments
                if payment.type == PAYMENT_TYPE_COOP_SHARES
            ]
        if purpose == INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP:
            return [
                payment
                for payment in payments
                if payment.type == PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP
            ]
        # The product contracts invoice: every payment type except coop shares, and the association
        # membership fee only while it is not billed on its own invoice.
        excluded = set(COOP_SHARES_PAYMENT_TYPES)
        if get_parameter_value(
            key=ParameterKeys.INVOICE_ASSOCIATION_MEMBERSHIP_SEPARATE_INVOICE,
            cache=cache,
        ):
            excluded.add(PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP)
        return [payment for payment in payments if payment.type not in excluded]

    @classmethod
    def get_payment_anchor_date(cls, payment: Payment) -> datetime.date:
        """The date that assigns a payment to an invoice period (see the class docstring)."""
        return payment.subscription_payment_range_start or payment.due_date

    @classmethod
    def _build_item_for_payment(
        cls,
        payment: Payment,
        member: Member,
        cache: dict,
    ) -> InvoiceItem:
        range_start = payment.subscription_payment_range_start
        range_end = payment.subscription_payment_range_end
        # A coop share is a capital contribution, not a service: it has no service period, even when
        # the stored payment carries a range.
        if payment.type == PAYMENT_TYPE_COOP_SHARES:
            range_start = range_end = None
        if range_start is None or range_end is None:
            tax_range_start = tax_range_end = payment.due_date
            period_text = f"fällig am {format_date(payment.due_date)}"
        else:
            tax_range_start, tax_range_end = range_start, range_end
            period_text = f"{format_date(range_start)} – {format_date(range_end)}"

        label = cls._get_label(source=payment.type)
        if payment.type == PAYMENT_TYPE_DELIVERY_CHARGE and payment.pickup_location:
            label = f"{label} {payment.pickup_location.name}"
        if payment.instalment_number is not None:
            label = f"{label}, Rate {payment.instalment_number}"

        item = cls._build_item(
            member=member,
            source=payment.type,
            description=format_item_description(label=label, period_text=period_text),
            amount_gross=payment.amount,
            tax_range_start=tax_range_start,
            tax_range_end=tax_range_end,
            payment=payment,
            cache=cache,
        )
        quantity = get_quantity(payment=payment, kind=item.kind)
        item.quantity = quantity
        item.unit_price_net = get_unit_price_net(
            amount_net=item.amount_net, quantity=quantity
        )
        return item

    @classmethod
    def _build_item(
        cls,
        member: Member,
        source: str,
        description: str,
        amount_gross: Decimal,
        tax_range_start: datetime.date,
        tax_range_end: datetime.date,
        payment: Payment | None,
        cache: dict,
    ) -> InvoiceItem:
        tax_rate_percent = cls._get_tax_rate_percent(
            member=member,
            source=source,
            range_start=tax_range_start,
            range_end=tax_range_end,
            cache=cache,
        )
        amount_net = cls._get_net_amount(
            amount_gross=amount_gross, tax_rate_percent=tax_rate_percent
        )
        return InvoiceItem(
            payment=payment,
            description=cls._truncate(description),
            kind=ITEM_KIND_BY_SOURCE.get(source, INVOICE_ITEM_KIND_PRODUCT),
            quantity=Decimal("1.00"),
            unit_price_net=amount_net,
            tax_rate=tax_rate_percent,
            amount_net=amount_net,
            amount_gross=amount_gross,
        )

    @classmethod
    def _get_label(cls, source: str) -> str:
        # Every source that is not listed is the name of a product type.
        return LABEL_BY_SOURCE.get(source, source)

    @classmethod
    def _truncate(cls, text: str) -> str:
        if len(text) <= MAX_LENGTH_OF_ITEM_DESCRIPTION:
            return text
        return text[: MAX_LENGTH_OF_ITEM_DESCRIPTION - 1] + "…"

    @classmethod
    def _get_net_amount(cls, amount_gross: Decimal, tax_rate_percent: Decimal):
        divisor = Decimal(1) + tax_rate_percent / Decimal(100)
        return (amount_gross / divisor).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    @classmethod
    def _get_tax_rate_percent(
        cls,
        member: Member,
        source: str,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> Decimal:
        if source in SOURCES_WITHOUT_PRODUCT_TYPE:
            return INVOICE_FALLBACK_TAX_RATE_PERCENT

        product_types = cls._get_product_types_of_source(
            member=member,
            source=source,
            range_start=range_start,
            range_end=range_end,
            cache=cache,
        )
        tax_rate_fraction = cls._get_common_tax_rate_fraction(
            product_types=product_types, at_date=range_start, cache=cache
        )
        if tax_rate_fraction is None:
            cls._add_tax_rate_fallback_notice(
                cache=cache, source=source, product_type_count=len(product_types)
            )
            return INVOICE_FALLBACK_TAX_RATE_PERCENT

        if not Decimal(0) <= tax_rate_fraction <= Decimal(1):
            raise TapirImproperlyConfigured(
                f"The tax rate {tax_rate_fraction} of '{source}' is not a fraction between 0 and 1."
            )
        return (tax_rate_fraction * 100).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    @classmethod
    def _get_product_types_of_source(
        cls,
        member: Member,
        source: str,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> set[ProductType]:
        product_types_with_that_name = {
            product_type
            for product_type in TapirCache.get_all_product_types(cache=cache)
            if product_type.name == source
        }
        if len(product_types_with_that_name) > 0:
            return product_types_with_that_name

        return {
            subscription.product.type
            for subscription in TapirCache.get_all_subscriptions_for_member(
                member_id=member.id, cache=cache
            )
            if DateRangeOverlapChecker.do_ranges_overlap(
                range_1_start=subscription.start_date,
                range_1_end=subscription.end_date,
                range_2_start=range_start,
                range_2_end=range_end,
            )
        }

    @classmethod
    def _get_common_tax_rate_fraction(
        cls, product_types: Iterable[ProductType], at_date: datetime.date, cache: dict
    ) -> Decimal | None:
        tax_rates = {
            Decimal(
                str(
                    TaxRateService.get_tax_rate(
                        product_type=product_type, at_date=at_date, cache=cache
                    )
                )
            )
            for product_type in product_types
        }
        if len(tax_rates) != 1:
            return None
        return tax_rates.pop()
