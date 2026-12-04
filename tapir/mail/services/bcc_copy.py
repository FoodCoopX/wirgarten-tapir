from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from tapir.mail.config import BccProvider


class BccCopy:
    @classmethod
    def build(
        cls,
        original: EmailMultiAlternatives,
        html: str,
        bcc_provider: BccProvider | None,
    ) -> EmailMultiAlternatives | None:
        bcc_addresses = cls._get_bcc_addresses(bcc_provider)
        if not bcc_addresses:
            return None

        copy = EmailMultiAlternatives(
            subject=original.subject,
            body=html,
            to=bcc_addresses,
            from_email=settings.EMAIL_BOUNCE_ADDRESS,
            headers={**original.extra_headers, "To": ", ".join(original.to)},
            reply_to=original.reply_to,
        )
        copy.content_subtype = "html"
        return copy

    @staticmethod
    def _get_bcc_addresses(bcc_provider: BccProvider | None) -> list[str]:
        bcc_addresses = []
        if getattr(settings, "EMAIL_AUTO_BCC", None):
            bcc_addresses.append(settings.EMAIL_AUTO_BCC)

        if bcc_provider is not None:
            bcc_address = bcc_provider()
            if bcc_address:
                bcc_addresses.append(bcc_address)

        return bcc_addresses
