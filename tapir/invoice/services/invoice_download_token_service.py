"""Signed download tokens for invoices; no login needed but bound to one invoice."""

from django.core import signing
from django.http import Http404
from django.shortcuts import get_object_or_404

from tapir.invoice.models import Invoice

TOKEN_SALT = "tapir.invoice.download"
TOKEN_MAX_AGE_SECONDS = 30 * 24 * 60 * 60


def build_download_token(invoice: Invoice) -> str:
    return signing.dumps(str(invoice.id), salt=TOKEN_SALT)


def parse_download_token(token: str) -> Invoice:
    """The invoice behind a valid token; raises Http404 for expired or manipulated tokens."""
    try:
        invoice_id = signing.loads(
            token, salt=TOKEN_SALT, max_age=TOKEN_MAX_AGE_SECONDS
        )
    except signing.SignatureExpired as expired:
        raise Http404("Der Download-Link ist abgelaufen.") from expired
    except signing.BadSignature as bad_signature:
        raise Http404("Der Download-Link ist ungültig.") from bad_signature
    return get_object_or_404(Invoice, id=invoice_id)
