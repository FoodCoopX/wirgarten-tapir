from django.core.signing import BadSignature, TimestampSigner

from tapir.core.config import EXTRA_EMAIL_CONFIRMATION_LINK_VALIDITY
from tapir.wirgarten.models import MemberExtraEmail


class MemberExtraEmailConfirmationLinkService:
    SALT = "tapir.core.member_extra_email_confirmation"

    @classmethod
    def build_token(cls, extra_email: MemberExtraEmail) -> str:
        return TimestampSigner(salt=cls.SALT).sign(extra_email.id)

    @classmethod
    def get_extra_email_from_token(cls, token: str) -> MemberExtraEmail | None:
        try:
            extra_email_id = TimestampSigner(salt=cls.SALT).unsign(
                token,
                max_age=EXTRA_EMAIL_CONFIRMATION_LINK_VALIDITY,
            )
        except BadSignature:
            # also raised for expired links (SignatureExpired)
            return None

        return MemberExtraEmail.objects.filter(id=extra_email_id).first()
