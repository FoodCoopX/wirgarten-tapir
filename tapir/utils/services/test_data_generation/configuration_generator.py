import datetime

from tapir.associations.models import AssociationMembershipType
from tapir.configuration.models import TapirParameter
from tapir.core.config import (
    LEGAL_STATUS_COOPERATIVE,
    LEGAL_STATUS_ASSOCIATION,
    LEGAL_STATUS_COMPANY,
    THEME_TEST,
    THEME_VIERLANDE,
)
from tapir.pickup_locations.config import PICKING_MODE_BASKET, PICKING_MODE_SHARE
from tapir.utils.config import Organization
from tapir.utils.services.test_data_generation.vierlande_generator import (
    VierlandeGenerator,
)
from tapir.wirgarten.parameter_keys import ParameterKeys


class ConfigurationGenerator:
    @classmethod
    def update_settings_for_organization(cls, organization):
        TapirParameter.objects.filter(key=ParameterKeys.JOKERS_ENABLED).update(
            value=organization
            in [
                Organization.BIOTOP,
                Organization.VEREIN,
                Organization.VIERLANDE,
                Organization.BAKERY,
            ]
        )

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
        ).update(value=legal_statuses[organization])

        organisation_theme = (
            THEME_VIERLANDE if organization == Organization.VIERLANDE else THEME_TEST
        )
        TapirParameter.objects.filter(key=ParameterKeys.ORGANISATION_THEME).update(
            value=organisation_theme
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
            value=picking_modes[organization]
        )

        TapirParameter.objects.filter(
            key=ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL
        ).update(
            value=organization
            in [Organization.BIOTOP, Organization.MM, Organization.VIERLANDE]
        )

        TapirParameter.objects.filter(
            key=ParameterKeys.SUPPLIER_LIST_PRODUCT_TYPES
        ).update(value="Hühneranteil")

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
            value=delivery_day[organization]
        )

        if organization == Organization.BIOTOP:
            TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(
                value=5
            )
            TapirParameter.objects.filter(
                key=ParameterKeys.COOP_SHARES_INDEPENDENT_FROM_HARVEST_SHARES
            ).update(value=True)

        TapirParameter.objects.filter(
            key=ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES
        ).update(value=organization == Organization.WIRGARTEN)

        coop_share_prices = {
            Organization.BIOTOP: 150,
            Organization.WIRGARTEN: 50,
        }
        TapirParameter.objects.filter(key=ParameterKeys.COOP_SHARE_PRICE).update(
            value=coop_share_prices.get(organization, 50)
        )

        coop_min_shares = {Organization.BIOTOP: 1}
        TapirParameter.objects.filter(key=ParameterKeys.COOP_MIN_SHARES).update(
            value=coop_min_shares.get(organization, 2)
        )

        TapirParameter.objects.filter(
            key=ParameterKeys.ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS
        ).update(value=organization == Organization.VIERLANDE)

        if organization == Organization.BIOTOP:
            TapirParameter.objects.filter(
                key=ParameterKeys.MEMBER_NUMBER_PREFIX
            ).update(value="BT")
        TapirParameter.objects.filter(
            key=ParameterKeys.MEMBER_NUMBER_ZERO_PAD_LENGTH
        ).update(value=4)

        today = datetime.date.today()
        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_START_DATE).update(
            value=(today - datetime.timedelta(days=365)).replace(day=1)
        )

        TapirParameter.objects.filter(
            key=ParameterKeys.PAYMENT_ORGANISATION_IBAN
        ).update(value="DE00TEST")
        TapirParameter.objects.filter(
            key=ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER
        ).update(value="DE98ZZZ09999999999")

        TapirParameter.objects.filter(
            key=ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES
        ).update(value=True)

        if organization == Organization.VEREIN:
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

        if organization == Organization.VIERLANDE:
            VierlandeGenerator.update_configuration()
