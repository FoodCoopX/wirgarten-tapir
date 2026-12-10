"""Template helpers for the member dashboard card.

The member detail page is rendered by the legacy ``wirgarten`` view, so the invoice card pulls its
data itself instead of requiring new context there.
"""

from django import template
from django.conf import settings

from tapir.configuration.parameter import get_parameter_value
from tapir.invoice.services.invoice_mail_sender import InvoiceMailSender
from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_today

register = template.Library()


@register.simple_tag
def invoice_feature_enabled(cache) -> bool:
    return bool(
        settings.INVOICE_MODULE_ENABLED
        and get_parameter_value(key=ParameterKeys.INVOICE_ENABLED, cache=cache)
    )


@register.simple_tag
def member_invoice_overview(member, cache, is_invoice_admin: bool = False) -> dict:
    """The data of the "Rechnungen" card; see MemberInvoiceOverviewService."""
    if not is_invoice_admin and not get_parameter_value(
        key=ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, cache=cache
    ):
        return {
            "current_period": None,
            "next_period": None,
            "past_periods": [],
        }
    return MemberInvoiceOverviewService.get_overview(member=member, cache=cache)


@register.filter
def invoice_mailable(invoice) -> bool:
    cache = {}
    return InvoiceMailSender.is_mailable(
        invoice=invoice, cache=cache, reference_date=get_today(cache=cache)
    )
