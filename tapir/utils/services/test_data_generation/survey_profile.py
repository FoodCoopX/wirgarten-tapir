"""Test-data profiles for the real organisations.

Each profile models one organisation's tax setup: product rates, the delivery charge, the
membership and the solidarity contribution. The generic example columns and the apple-juice sale
are deliberately not modelled. Vierlande keeps its own generator
(``VierlandeGenerator.apply_tax_profile``), so it is not part of this registry.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from tapir.associations.models import (
    AssociationMembershipType,
    AssociationMembershipTypePrice,
)
from tapir.configuration.models import TapirParameter
from tapir.core.config import (
    LEGAL_STATUS_ASSOCIATION,
    LEGAL_STATUS_COMPANY,
    LEGAL_STATUS_COOPERATIVE,
    THEME_TEST,
)
from tapir.invoice.config import (
    DELIVERY_CHARGE_TAX_CATEGORY_FOLLOW_PRODUCTS,
    DELIVERY_CHARGE_TAX_CATEGORY_OUT_OF_SCOPE,
    DELIVERY_CHARGE_TAX_CATEGORY_TAX_RATE,
    INVOICE_TAX_REGIME_SECTION_24,
    INVOICE_TAX_REGIME_STANDARD,
)
from tapir.invoice.services.tax_rate_validator import to_tax_rate_fraction
from tapir.utils.config import Organization
from tapir.wirgarten.models import GrowingPeriod, ProductType, TaxRate
from tapir.wirgarten.parameter_keys import ParameterKeys


@dataclass(frozen=True)
class SurveyProfile:
    organization: Organization
    display_name: str
    base_organization: Organization
    legal_status: str
    default_product_rate_percent: Decimal
    product_rates_percent: dict[str, Decimal] = field(default_factory=dict)
    delivery_charge_enabled: bool = False
    delivery_charge_tax_category: str = DELIVERY_CHARGE_TAX_CATEGORY_FOLLOW_PRODUCTS
    delivery_charge_tax_rate_percent: Decimal | None = None
    membership_fee: bool = False
    solidarity_category: str = "O"
    solidarity_rate_percent: Decimal | None = None
    tax_regime: str = INVOICE_TAX_REGIME_STANDARD
    member_number_prefix: str = ""

    @classmethod
    def get(cls, organization: Organization) -> "SurveyProfile | None":
        return SURVEY_PROFILES.get(organization)

    def apply_configuration(self) -> None:
        first_period = GrowingPeriod.objects.order_by("start_date").first()
        period_start = first_period.start_date if first_period is not None else None

        self._set_parameter(ParameterKeys.ORGANISATION_LEGAL_STATUS, self.legal_status)
        self._set_parameter(ParameterKeys.ORGANISATION_THEME, THEME_TEST)
        self._set_parameter(
            ParameterKeys.MEMBER_NUMBER_PREFIX, self.member_number_prefix
        )
        self._set_parameter(
            ParameterKeys.DELIVERY_CHARGE_PER_PICKUP_LOCATION_ENABLED,
            self.delivery_charge_enabled,
        )
        self._set_parameter(
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY,
            self.delivery_charge_tax_category,
        )
        self._set_parameter(
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT,
            self.delivery_charge_tax_rate_percent or Decimal(0),
        )
        self._set_parameter(ParameterKeys.INVOICE_TAX_REGIME, self.tax_regime)
        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            self.solidarity_category,
        )
        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT,
            self.solidarity_rate_percent or Decimal(0),
        )
        self._set_parameter(ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY, "O")
        self._set_parameter(
            ParameterKeys.ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS, False
        )

        ProductType.objects.update(tax_category="TAX_RATE")

        if period_start is not None:
            for product_type in ProductType.objects.all():
                percent = self.product_rates_percent.get(
                    product_type.name, self.default_product_rate_percent
                )
                TaxRate.objects.update_or_create(
                    product_type=product_type,
                    valid_from=period_start,
                    defaults={"tax_rate": to_tax_rate_fraction(percent)},
                )

        self._apply_membership_types(period_start)

    def _apply_membership_types(self, period_start) -> None:
        AssociationMembershipType.objects.update(tax_category="O")
        if not self.membership_fee:
            AssociationMembershipType.objects.all().delete()
            return

        membership_types = list(AssociationMembershipType.objects.order_by("name"))
        if len(membership_types) == 0:
            membership_types = [
                AssociationMembershipType.objects.create(
                    name="Mitgliedsbeitrag",
                    order_in_bestell_wizard=1,
                    description_in_bestell_wizard="Mitgliedsbeitrag (Testdaten).",
                )
            ]

        if period_start is not None:
            for membership_type in membership_types:
                AssociationMembershipTypePrice.objects.update_or_create(
                    type=membership_type,
                    valid_from=period_start,
                    defaults={"price": Decimal("5.00")},
                )

    @staticmethod
    def _set_parameter(key: str, value) -> None:
        TapirParameter.objects.filter(key=key).update(value=str(value))


SCHINKELER_HOEFE = SurveyProfile(
    organization=Organization.SCHINKELER_HOEFE,
    display_name="Schinkeler Höfe",
    base_organization=Organization.VEREIN,
    legal_status=LEGAL_STATUS_ASSOCIATION,
    default_product_rate_percent=Decimal("7"),
    product_rates_percent={"Hühneranteile": Decimal("7.8")},
    membership_fee=True,
    solidarity_category="S",
    solidarity_rate_percent=Decimal("7"),
    member_number_prefix="SH",
)

BIOTOP = SurveyProfile(
    organization=Organization.BIOTOP,
    display_name="Biotop Oberland",
    base_organization=Organization.BIOTOP,
    legal_status=LEGAL_STATUS_COOPERATIVE,
    default_product_rate_percent=Decimal("7"),
    solidarity_category="E",
    member_number_prefix="BT",
)

SUPERSCHMELZ = SurveyProfile(
    organization=Organization.SUPERSCHMELZ,
    display_name="Solawi Superschmelz",
    base_organization=Organization.WIRGARTEN,
    legal_status=LEGAL_STATUS_COOPERATIVE,
    default_product_rate_percent=Decimal("7"),
    delivery_charge_enabled=True,
    delivery_charge_tax_category=DELIVERY_CHARGE_TAX_CATEGORY_TAX_RATE,
    delivery_charge_tax_rate_percent=Decimal("19"),
    solidarity_category="S",
    solidarity_rate_percent=Decimal("7"),
    member_number_prefix="SS",
)

KATRINGER = SurveyProfile(
    organization=Organization.KATRINGER,
    display_name="Katringer Grünzeug",
    base_organization=Organization.WIRGARTEN,
    legal_status=LEGAL_STATUS_COOPERATIVE,
    default_product_rate_percent=Decimal("7.8"),
    solidarity_category="S",
    solidarity_rate_percent=Decimal("7.8"),
    tax_regime=INVOICE_TAX_REGIME_SECTION_24,
    member_number_prefix="KA",
)

HALL = SurveyProfile(
    organization=Organization.HALL,
    display_name="Solawi Hall",
    base_organization=Organization.WIRGARTEN,
    legal_status=LEGAL_STATUS_COOPERATIVE,
    default_product_rate_percent=Decimal("7.8"),
    solidarity_category="S",
    solidarity_rate_percent=Decimal("7.8"),
    tax_regime=INVOICE_TAX_REGIME_SECTION_24,
    member_number_prefix="HA",
)

LANDLMUEHLE = SurveyProfile(
    organization=Organization.LANDLMUEHLE,
    display_name="Solawi Landlmühle",
    base_organization=Organization.WIRGARTEN,
    legal_status=LEGAL_STATUS_COOPERATIVE,
    default_product_rate_percent=Decimal("7"),
    solidarity_category="S",
    solidarity_rate_percent=Decimal("7"),
    member_number_prefix="LM",
)

FALKENHOF = SurveyProfile(
    organization=Organization.FALKENHOF,
    display_name="Solawi Falkenhof",
    base_organization=Organization.VEREIN,
    legal_status=LEGAL_STATUS_COMPANY,
    default_product_rate_percent=Decimal("7.8"),
    solidarity_category="S",
    solidarity_rate_percent=Decimal("7.8"),
    tax_regime=INVOICE_TAX_REGIME_SECTION_24,
    member_number_prefix="FA",
)

LEISTENMUEHLE = SurveyProfile(
    organization=Organization.LEISTENMUEHLE,
    display_name="Leistenmühle Solawi",
    base_organization=Organization.VEREIN,
    legal_status=LEGAL_STATUS_COMPANY,
    default_product_rate_percent=Decimal("7"),
    solidarity_category="S",
    solidarity_rate_percent=Decimal("7"),
    member_number_prefix="LE",
)

TANNBERG = SurveyProfile(
    organization=Organization.TANNBERG,
    display_name="Solawi Tannberg",
    base_organization=Organization.VEREIN,
    legal_status=LEGAL_STATUS_COMPANY,
    default_product_rate_percent=Decimal("10"),
    solidarity_category="S",
    solidarity_rate_percent=Decimal("10"),
    tax_regime=INVOICE_TAX_REGIME_SECTION_24,
    member_number_prefix="TA",
)

ODERSCHWALBE = SurveyProfile(
    organization=Organization.ODERSCHWALBE,
    display_name="Solawi OderSchwalbe",
    base_organization=Organization.VEREIN,
    legal_status=LEGAL_STATUS_ASSOCIATION,
    default_product_rate_percent=Decimal("7"),
    delivery_charge_enabled=False,
    delivery_charge_tax_category=DELIVERY_CHARGE_TAX_CATEGORY_TAX_RATE,
    delivery_charge_tax_rate_percent=Decimal("19"),
    membership_fee=True,
    solidarity_category="O",
    member_number_prefix="OS",
)

WIRGARTEN = SurveyProfile(
    organization=Organization.WIRGARTEN,
    display_name="WirGarten Lüneburg",
    base_organization=Organization.WIRGARTEN,
    legal_status=LEGAL_STATUS_COOPERATIVE,
    default_product_rate_percent=Decimal("7"),
    solidarity_category="S",
    solidarity_rate_percent=Decimal("7"),
    member_number_prefix="WG",
)

SURVEY_PROFILES: dict[Organization, SurveyProfile] = {
    profile.organization: profile
    for profile in [
        SCHINKELER_HOEFE,
        BIOTOP,
        SUPERSCHMELZ,
        KATRINGER,
        HALL,
        LANDLMUEHLE,
        FALKENHOF,
        LEISTENMUEHLE,
        TANNBERG,
        ODERSCHWALBE,
        WIRGARTEN,
    ]
}


def get(organization: Organization) -> SurveyProfile | None:
    return SURVEY_PROFILES.get(organization)
