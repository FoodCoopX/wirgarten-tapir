"""Checks the settings an EN 16931 / ZUGFeRD invoice needs, and the two things that only exist
per member (the SEPA mandate reference and the buyer address).

Everything listed here comes from the e-invoice validator's findings:

* BR-CO-26 / BR-S-02 -> seller VAT id,
* BG-5 / BR-DE-4 -> seller name, street, post code and city,
* PEPPOL-EN16931-R020 / R010 -> electronic address of seller and buyer,
* BR-DE-2 -> seller contact,
* BR-DE-30 -> bank assigned creditor identifier (BT-90),
* PEPPOL-EN16931-R061 -> mandate reference (BT-89) of the member.

The renderer treats the result as a **hard gate**: while something is missing it does not write a
ZUGFeRD file (the plain PDF is still produced) and logs every missing field. The configuration UI
has to show and enforce the same list.

Note the site address convention: ``SITE_CITY`` holds "post code and city" in one value, so the
post code is split off here instead of introducing a second parameter that would duplicate it.
"""

from tapir.configuration.parameter import get_parameter_value
from tapir.invoice.config import INVOICE_TAX_CATEGORY_OUT_OF_SCOPE
from tapir.payments.services.mandate_reference_provider import (
    MandateReferenceProvider,
)
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys


def split_postcode_and_city(postcode_and_city: str) -> tuple[str, str]:
    """ "21339 Lüneburg" -> ("21339", "Lüneburg"); no leading digits -> ("", whole value)."""
    value = (postcode_and_city or "").strip()
    head, separator, tail = value.partition(" ")
    if separator and head.isdigit():
        return head, tail.strip()
    return "", value


class InvoiceSettingsValidator:
    @classmethod
    def get_mandate_reference(cls, member: Member, cache: dict) -> str:
        mandate_reference = MandateReferenceProvider.get_mandate_ref(
            member=member, cache=cache
        )
        return "" if mandate_reference is None else mandate_reference.ref

    @classmethod
    def get_missing_zugferd_settings(
        cls,
        cache: dict,
        member: Member | None = None,
        tax_categories: set[str] | None = None,
    ) -> list[str]:
        """All missing mandatory settings, as human readable labels with their parameter key."""
        missing = []

        def require(value, label: str) -> None:
            if not str(value or "").strip():
                missing.append(label)

        is_out_of_scope = (
            tax_categories is not None
            and len(tax_categories) > 0
            and tax_categories == {INVOICE_TAX_CATEGORY_OUT_OF_SCOPE}
        )
        vat_id = get_parameter_value(key=ParameterKeys.INVOICE_VAT_ID, cache=cache)
        tax_number = get_parameter_value(
            key=ParameterKeys.INVOICE_TAX_NUMBER, cache=cache
        )
        if is_out_of_scope:
            require(
                tax_number,
                "Steuernummer des Betriebs (wirgarten.invoice.tax_number)",
            )
        elif not str(vat_id or "").strip() and not str(tax_number or "").strip():
            missing.append(
                "USt-IdNr. oder Steuernummer des Betriebs "
                "(wirgarten.invoice.vat_id / wirgarten.invoice.tax_number)"
            )
        require(
            get_parameter_value(
                key=ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER, cache=cache
            ),
            "Gläubiger-Identifikationsnummer (wirgarten.payment.creditor_identifier)",
        )
        require(
            get_parameter_value(key=ParameterKeys.SITE_NAME, cache=cache),
            "Name des Betriebs (wirgarten.site.name)",
        )
        require(
            get_parameter_value(key=ParameterKeys.SITE_STREET, cache=cache),
            "Straße und Hausnummer des Betriebs (wirgarten.site.street)",
        )
        postcode, city = split_postcode_and_city(
            get_parameter_value(key=ParameterKeys.SITE_CITY, cache=cache)
        )
        if not postcode:
            missing.append(
                "Postleitzahl des Betriebs (wirgarten.site.city muss mit der PLZ beginnen)"
            )
        if not city:
            missing.append("Ort des Betriebs (wirgarten.site.city)")
        require(
            get_parameter_value(key=ParameterKeys.SITE_EMAIL, cache=cache),
            "Kontakt-E-Mail des Betriebs (wirgarten.site.email)",
        )
        require(
            get_parameter_value(key=ParameterKeys.SITE_ADMIN_NAME, cache=cache),
            "Name des Ansprechpartners (wirgarten.site.admin_name)",
        )
        if not (
            get_parameter_value(key=ParameterKeys.SITE_ADMIN_EMAIL, cache=cache)
            or get_parameter_value(key=ParameterKeys.SITE_ADMIN_TELEPHONE, cache=cache)
        ):
            missing.append(
                "E-Mail oder Telefon des Ansprechpartners "
                "(wirgarten.site.admin_email / wirgarten.site.admin_telephone)"
            )

        if member is not None:
            missing.extend(cls._get_missing_member_settings(member=member, cache=cache))

        return missing

    @classmethod
    def _get_missing_member_settings(cls, member: Member, cache: dict) -> list[str]:
        missing = []
        if not (member.street or "").strip():
            missing.append(f"Straße des Mitglieds {member.id} (Mitgliedsadresse)")
        if not (member.postcode or "").strip() or not (member.city or "").strip():
            missing.append(f"PLZ und Ort des Mitglieds {member.id} (Mitgliedsadresse)")
        if not (member.email or "").strip():
            missing.append(f"E-Mail des Mitglieds {member.id} (elektronische Adresse)")
        if not cls.get_mandate_reference(member=member, cache=cache):
            missing.append(f"SEPA-Mandatsreferenz des Mitglieds {member.id}")
        return missing

    @classmethod
    def has_zugferd_settings(
        cls,
        cache: dict,
        member: Member | None = None,
        tax_categories: set[str] | None = None,
    ) -> bool:
        return (
            len(
                cls.get_missing_zugferd_settings(
                    cache=cache,
                    member=member,
                    tax_categories=tax_categories,
                )
            )
            == 0
        )
