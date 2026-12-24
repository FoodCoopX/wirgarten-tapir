import datetime
from decimal import Decimal

from tapir.configuration.models import TapirParameter
from tapir.core.config import LEGAL_STATUS_ASSOCIATION, LEGAL_STATUS_COOPERATIVE
from tapir.deliveries.config import (
    DELIVERY_DONATION_MODE_ALWAYS_POSSIBLE,
    DELIVERY_DONATION_MODE_DISABLED,
    JOKER_TERM_PAUSE,
)
from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.services.payments_help_text_settings_builder import (
    PaymentsHelpTextSettingsBuilder,
)
from tapir.wirgarten.constants import CUSTOM_CYCLE, NO_DELIVERY, WEEKLY
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductFactory,
    ProductTypeFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestBuildSettings(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(self, datetime.datetime(year=2026, month=12, day=8))

    @staticmethod
    def set_parameter(key: str, value):
        TapirParameter.objects.filter(key=key).update(value=value)

    @staticmethod
    def create_subscription(
        member, product_type_name: str, delivery_cycle: str, end_date
    ):
        period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )
        SubscriptionFactory.create(
            member=member,
            period=period,
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=end_date,
            product=ProductFactory.create(
                type=ProductTypeFactory.create(
                    name=product_type_name, delivery_cycle=delivery_cycle
                )
            ),
        )

    def test_buildSettings_default_returnsConfiguredValues(self):
        self.set_parameter(ParameterKeys.PAYMENT_DUE_DAY, 5)
        self.set_parameter(
            ParameterKeys.PAYMENT_DEFAULT_RHYTHM, MemberPaymentRhythm.Rhythm.MONTHLY
        )
        self.set_parameter(
            ParameterKeys.PAYMENT_PARTIAL_MONTH_PROPORTIONAL_START_DATE,
            datetime.date(year=2027, month=3, day=1),
        )
        self.set_parameter(ParameterKeys.JOKERS_ENABLED, True)
        self.set_parameter(ParameterKeys.JOKERS_CREATE_MEMBER_CREDITS, True)
        self.set_parameter(
            ParameterKeys.DELIVERY_DONATION_MODE, DELIVERY_DONATION_MODE_DISABLED
        )
        self.set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_COOPERATIVE
        )
        self.set_parameter(ParameterKeys.COOP_SHARES_INSTALMENTS_ENABLED, False)
        self.set_parameter(ParameterKeys.PAYMENT_EXPORT_EXCLUSION_ENABLED, False)
        self.set_parameter(ParameterKeys.SITE_EMAIL, "kontakt@example.com")

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=MemberFactory.create(), cache={}
        )

        self.assertEqual(
            {
                "payment_due_day": 5,
                "payment_rhythm": MemberPaymentRhythm.Rhythm.MONTHLY,
                "partial_month_proportional_mode_active": False,
                "partial_month_proportional_start_date": datetime.date(
                    year=2027, month=3, day=1
                ),
                "joker_credits_enabled": True,
                "joker_wording": {
                    "singular": "Joker",
                    "plural": "Joker",
                    "infinitive": "einsetzen",
                    "participle": "eingesetzt",
                },
                "delivery_donation_enabled": False,
                "export_exclusion_enabled": False,
                "contact_email": "kontakt@example.com",
                "legal_status": LEGAL_STATUS_COOPERATIVE,
                "association_fee_waived_with_products": False,
                "coop_share_instalment_amount": None,
                "product_types_priced_per_delivery": [],
                "product_types_without_delivery": [],
            },
            settings,
        )

    def test_buildSettings_memberHasOwnRhythm_returnsMemberRhythm(self):
        self.set_parameter(
            ParameterKeys.PAYMENT_DEFAULT_RHYTHM, MemberPaymentRhythm.Rhythm.MONTHLY
        )
        member = MemberFactory.create()
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.QUARTERLY,
            valid_from=datetime.date(year=2026, month=1, day=1),
        )

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=member, cache={}
        )

        self.assertEqual(
            MemberPaymentRhythm.Rhythm.QUARTERLY, settings["payment_rhythm"]
        )

    def test_buildSettings_proportionalStartDateIsThisMonth_modeIsActive(self):
        self.set_parameter(
            ParameterKeys.PAYMENT_PARTIAL_MONTH_PROPORTIONAL_START_DATE,
            datetime.date(year=2026, month=12, day=1),
        )

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=MemberFactory.create(), cache={}
        )

        self.assertTrue(settings["partial_month_proportional_mode_active"])

    def test_buildSettings_jokersDisabled_jokerCreditsDisabled(self):
        self.set_parameter(ParameterKeys.JOKERS_ENABLED, False)
        self.set_parameter(ParameterKeys.JOKERS_CREATE_MEMBER_CREDITS, True)

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=MemberFactory.create(), cache={}
        )

        self.assertFalse(settings["joker_credits_enabled"])

    def test_buildSettings_jokerCreditsNotCreated_jokerCreditsDisabled(self):
        self.set_parameter(ParameterKeys.JOKERS_ENABLED, True)
        self.set_parameter(ParameterKeys.JOKERS_CREATE_MEMBER_CREDITS, False)

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=MemberFactory.create(), cache={}
        )

        self.assertFalse(settings["joker_credits_enabled"])

    def test_buildSettings_jokerTermPause_returnsPauseWording(self):
        self.set_parameter(ParameterKeys.JOKERS_TERM, JOKER_TERM_PAUSE)

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=MemberFactory.create(), cache={}
        )

        self.assertEqual("Pausen", settings["joker_wording"]["plural"])
        self.assertEqual("eingelegt", settings["joker_wording"]["participle"])

    def test_buildSettings_donationPossible_donationEnabled(self):
        self.set_parameter(
            ParameterKeys.DELIVERY_DONATION_MODE, DELIVERY_DONATION_MODE_ALWAYS_POSSIBLE
        )

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=MemberFactory.create(), cache={}
        )

        self.assertTrue(settings["delivery_donation_enabled"])

    def test_buildSettings_cooperativeWithInstalments_returnsInstalmentAmount(self):
        self.set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_COOPERATIVE
        )
        self.set_parameter(ParameterKeys.COOP_SHARES_INSTALMENTS_ENABLED, True)
        self.set_parameter(ParameterKeys.COOP_SHARES_INSTALMENT_AMOUNT, 10)

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=MemberFactory.create(), cache={}
        )

        self.assertEqual(Decimal(10), settings["coop_share_instalment_amount"])

    def test_buildSettings_associationWithInstalmentsEnabled_noInstalmentAmount(
        self,
    ):
        self.set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self.set_parameter(ParameterKeys.COOP_SHARES_INSTALMENTS_ENABLED, True)

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=MemberFactory.create(), cache={}
        )

        self.assertEqual(LEGAL_STATUS_ASSOCIATION, settings["legal_status"])
        self.assertIsNone(settings["coop_share_instalment_amount"])

    def test_buildSettings_memberHasContractsWithSpecialDeliveryCycles_returnsTheirProductTypes(
        self,
    ):
        member = MemberFactory.create()
        current_end_date = datetime.date(year=2026, month=12, day=31)
        self.create_subscription(member, "Brot", CUSTOM_CYCLE[0], current_end_date)
        self.create_subscription(member, "Eier", CUSTOM_CYCLE[0], current_end_date)
        self.create_subscription(
            member, "Fördermitgliedschaft", NO_DELIVERY[0], current_end_date
        )
        self.create_subscription(member, "Gemüse", WEEKLY[0], current_end_date)
        self.create_subscription(
            member, "Käse", CUSTOM_CYCLE[0], datetime.date(year=2026, month=11, day=30)
        )
        self.create_subscription(
            MemberFactory.create(), "Honig", CUSTOM_CYCLE[0], current_end_date
        )

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=member, cache={}
        )

        self.assertEqual(
            ["Brot", "Eier"], settings["product_types_priced_per_delivery"]
        )
        self.assertEqual(
            ["Fördermitgliedschaft"], settings["product_types_without_delivery"]
        )

    def test_buildSettings_paymentExportExclusionEnabled_returnsExportExclusionEnabled(
        self,
    ):
        member = MemberFactory.create()

        self.assertFalse(
            PaymentsHelpTextSettingsBuilder.build_settings(member=member, cache={})[
                "export_exclusion_enabled"
            ]
        )

        self.set_parameter(ParameterKeys.PAYMENT_EXPORT_EXCLUSION_ENABLED, True)

        self.assertTrue(
            PaymentsHelpTextSettingsBuilder.build_settings(member=member, cache={})[
                "export_exclusion_enabled"
            ]
        )

    def test_buildSettings_associationFeeWaivedWithProducts_returnsFeeWaived(self):
        self.set_parameter(
            ParameterKeys.ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS, True
        )

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=MemberFactory.create(), cache={}
        )

        self.assertTrue(settings["association_fee_waived_with_products"])
