import base64
import binascii
from dataclasses import dataclass

from django.conf import settings
from django.utils.crypto import constant_time_compare, salted_hmac


@dataclass(frozen=True)
class MailmanTemplateCredentials:
    username: str
    password: str


class MailmanTemplateCredentialsProvider:
    @staticmethod
    def get_credentials() -> MailmanTemplateCredentials:
        return MailmanTemplateCredentials(
            username=settings.MAILING_LIST_DOMAIN,
            password=salted_hmac(
                key_salt="mailman_templates",
                value=settings.MAILING_LIST_DOMAIN,
                algorithm="sha256",
            ).hexdigest(),
        )

    @classmethod
    def is_authorization_header_valid(cls, authorization_header: str | None) -> bool:
        if authorization_header is None:
            return False
        scheme, _, encoded_credentials = authorization_header.partition(" ")
        if scheme.lower() != "basic":
            return False
        try:
            decoded_credentials = base64.b64decode(
                encoded_credentials, validate=True
            ).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            return False
        username, _, password = decoded_credentials.partition(":")
        credentials = cls.get_credentials()
        is_username_valid = constant_time_compare(username, credentials.username)
        is_password_valid = constant_time_compare(password, credentials.password)
        return is_username_valid and is_password_valid
