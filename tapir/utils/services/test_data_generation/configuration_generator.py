import datetime

from tapir.associations.models import AssociationMembershipType
from tapir.configuration.models import TapirParameter
from tapir.core.config import (
    LEGAL_STATUS_COOPERATIVE,
    LEGAL_STATUS_ASSOCIATION,
    LEGAL_STATUS_COMPANY,
    THEME_VIERLANDE,
    THEME_TEST,
)
from tapir.pickup_locations.config import PICKING_MODE_BASKET, PICKING_MODE_SHARE
from tapir.utils.config import Organization
from tapir.utils.services.test_data_generation.survey_profile import SurveyProfile
from tapir.utils.services.test_data_generation.vierlande_generator import (
    VierlandeGenerator,
)
from tapir.wirgarten.models import ProductType
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_today


class ConfigurationGenerator:
    @classmethod
    def update_settings_for_organization(cls, organization):
        profile = SurveyProfile.get(organization)
        base = profile.base_organization if profile is not None else organization

        TapirParameter.objects.filter(key=ParameterKeys.JOKERS_ENABLED).update(
            value=base
            in [
                Organization.BIOTOP,
                Organization.VEREIN,
                Organization.VIERLANDE,
                Organization.BAKERY,
            ]
        )

        # The demo joker credits should carry the solidarity part, so point the demo at the
        # harvest-share type. This applies to every demo profile; the delivery charge stays a
        # Vierlande-only setting below.
        harvest_share_type = ProductType.objects.filter(name="Ernteanteile").first()
        if harvest_share_type is not None:
            TapirParameter.objects.filter(
                key=ParameterKeys.JOKERS_SOLIDARITY_CONTRIBUTION_PRODUCT_TYPE
            ).update(value=harvest_share_type.id)

        legal_statuses = {
            Organization.BIOTOP: LEGAL_STATUS_COOPERATIVE,
            Organization.WIRGARTEN: LEGAL_STATUS_COOPERATIVE,
            Organization.VEREIN: LEGAL_STATUS_ASSOCIATION,
            Organization.VIERLANDE: LEGAL_STATUS_ASSOCIATION,
            Organization.L2G: LEGAL_STATUS_COMPANY,
            Organization.MM: LEGAL_STATUS_COMPANY,
            Organization.BAKERY: LEGAL_STATUS_COOPERATIVE,
        }
        TapirParameter.objects.filter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS
        ).update(value=legal_statuses[base])

        TapirParameter.objects.filter(key=ParameterKeys.ORGANISATION_THEME).update(
            value=(THEME_VIERLANDE if base == Organization.VIERLANDE else THEME_TEST)
        )

        picking_modes = {
            Organization.BIOTOP: PICKING_MODE_BASKET,
            Organization.WIRGARTEN: PICKING_MODE_SHARE,
            Organization.VEREIN: PICKING_MODE_SHARE,
            Organization.VIERLANDE: PICKING_MODE_SHARE,
            Organization.L2G: PICKING_MODE_SHARE,
            Organization.MM: PICKING_MODE_SHARE,
            Organization.BAKERY: PICKING_MODE_SHARE,
        }
        TapirParameter.objects.filter(key=ParameterKeys.PICKING_MODE).update(
            value=picking_modes[base]
        )

        TapirParameter.objects.filter(
            key=ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL
        ).update(
            value=base in [Organization.BIOTOP, Organization.MM, Organization.VIERLANDE]
        )

        TapirParameter.objects.filter(
            key=ParameterKeys.SUPPLIER_LIST_PRODUCT_TYPES
        ).update(value="Hühneranteil")

        TapirParameter.objects.filter(
            key=ParameterKeys.ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS
        ).update(value=base == Organization.VIERLANDE)

        delivery_day = {
            Organization.BIOTOP: 4,
            Organization.WIRGARTEN: 2,
            Organization.VEREIN: 2,
            Organization.VIERLANDE: 2,
            Organization.L2G: 3,
            Organization.MM: 2,
            Organization.BAKERY: 1,
        }
        TapirParameter.objects.filter(key=ParameterKeys.DELIVERY_DAY).update(
            value=delivery_day[base]
        )

        if base == Organization.BIOTOP:
            TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(
                value=5
            )
            TapirParameter.objects.filter(
                key=ParameterKeys.COOP_SHARES_INDEPENDENT_FROM_HARVEST_SHARES
            ).update(value=True)

        TapirParameter.objects.filter(
            key=ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES
        ).update(value=base == Organization.WIRGARTEN)

        coop_share_prices = {
            Organization.BIOTOP: 150,
            Organization.WIRGARTEN: 50,
        }
        TapirParameter.objects.filter(key=ParameterKeys.COOP_SHARE_PRICE).update(
            value=coop_share_prices.get(base, 50)
        )

        coop_min_shares = {Organization.BIOTOP: 1}
        TapirParameter.objects.filter(key=ParameterKeys.COOP_MIN_SHARES).update(
            value=coop_min_shares.get(base, 2)
        )

        TapirParameter.objects.filter(
            key=ParameterKeys.ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS
        ).update(value=organization == Organization.VIERLANDE)

        if base == Organization.BIOTOP:
            TapirParameter.objects.filter(
                key=ParameterKeys.MEMBER_NUMBER_PREFIX
            ).update(value="BT")
        TapirParameter.objects.filter(
            key=ParameterKeys.MEMBER_NUMBER_ZERO_PAD_LENGTH
        ).update(value=4)

        today = get_today(cache={})
        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_START_DATE).update(
            value=(today - datetime.timedelta(days=365)).replace(day=1)
        )

        # Site identity, bank details and the invoice template texts: everything an EN 16931 /
        # ZUGFeRD invoice needs on top of the invoice parameters (see InvoiceSettingsValidator), plus
        # the texts the printed template shows. Plausible demo values mean a generated demo invoice
        # renders *with* its e-invoice part and looks like a real one.
        site_and_payment_settings = {
            ParameterKeys.SITE_NAME: "WirGarten Musterstadt eG",
            ParameterKeys.SITE_STREET: "Musterstraße 1",
            ParameterKeys.SITE_CITY: "12345 Musterstadt",
            ParameterKeys.SITE_EMAIL: "kontakt@example.com",
            ParameterKeys.SITE_ADMIN_NAME: "Erika Musterfrau",
            ParameterKeys.SITE_ADMIN_EMAIL: "verwaltung@example.com",
            ParameterKeys.SITE_ADMIN_TELEPHONE: "+49 4131 123456",
            ParameterKeys.PAYMENT_ORGANISATION_IBAN: "DE02120300000000202051",
            ParameterKeys.PAYMENT_ORGANISATION_BIC: "BYLADEM1001",
            ParameterKeys.PAYMENT_ORGANISATION_BANK_NAME: "GLS Bank",
            ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER: "DE98ZZZ09999999999",
            # A generated demo instance invoices by default, so its demo invoices are visible and
            # validated; the parameter definitions themselves stay off for a fresh production install.
            ParameterKeys.INVOICE_ENABLED: True,
            ParameterKeys.INVOICE_VALIDATE_RENDERED_PDF: True,
            ParameterKeys.INVOICE_VAT_ID: "DE123456789",
            ParameterKeys.INVOICE_TAX_NUMBER: "12/345/67890",
            ParameterKeys.INVOICE_PDF_INTRO_TEXT: (
                "Moin {vorname},\n"
                "anbei erhältst du die vereinbarte Rechnung für die genannten Leistungszeiträume."
            ),
            ParameterKeys.INVOICE_PDF_LEGAL_FOOTER_TEXT: (
                "Amtsgericht Hamburg HRB 12345\n"
                "Vorstand: Erika Musterfrau, Max Mustermann"
            ),
        }
        for key, value in site_and_payment_settings.items():
            TapirParameter.objects.filter(key=key).update(value=value)

        TapirParameter.objects.filter(
            key=ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES
        ).update(value=True)

        ProductType.objects.update(
            tax_category=("O" if base == Organization.VIERLANDE else "TAX_RATE")
        )
        AssociationMembershipType.objects.update(tax_category="O")
        for key in (
            ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY,
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
        ):
            TapirParameter.objects.filter(key=key).update(value="O")

        if base == Organization.VEREIN:
            AssociationMembershipType.objects.create(
                name="Test membership type 1",
                order_in_bestell_wizard=1,
                description_in_bestell_wizard="Test description 1",
                is_supporting_membership=True,
            )
            AssociationMembershipType.objects.create(
                name="Test membership type 2",
                order_in_bestell_wizard=2,
                description_in_bestell_wizard="Test description 2",
            )

        if base == Organization.VIERLANDE:
            TapirParameter.objects.filter(
                key=ParameterKeys.DELIVERY_CHARGE_PER_PICKUP_LOCATION_ENABLED
            ).update(value=True)
            VierlandeGenerator.update_configuration()
            VierlandeGenerator.apply_tax_profile()

        if profile is not None:
            profile.apply_configuration()
