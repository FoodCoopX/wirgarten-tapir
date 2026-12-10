"""Builds the mail tokens of the invoice mail, including the absolute download link.

The link has to be absolute because the mail leaves the application: it is the route from the API
layer plus ``settings.SITE_URL`` (the same approach the bidding round mail uses).
"""

from django.conf import settings
from django.urls import reverse

from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_download_token_service import build_download_token
from tapir.wirgarten.utils import format_currency, format_date


class InvoiceMailTokenBuilder:
    @classmethod
    def build_download_url(cls, invoice: Invoice) -> str:
        """A signed link that works without a login for 30 days."""
        path = reverse(
            "invoice:invoice_token_download", args=[build_download_token(invoice)]
        )
        return f"{settings.SITE_URL.rstrip('/')}{path}"

    @classmethod
    def build_token_data(cls, invoice: Invoice) -> dict:
        total_gross = sum(item.amount_gross for item in invoice.items.all())
        return {
            "invoice_number": invoice.number or "",
            "invoice_date": format_date(invoice.invoice_date),
            "period": (
                f"{format_date(invoice.period_start)} - {format_date(invoice.period_end)}"
            ),
            "amount": format_currency(total_gross),
            "due_date": (
                "" if invoice.due_date is None else format_date(invoice.due_date)
            ),
            "download_link": cls.build_download_url(invoice=invoice),
        }
