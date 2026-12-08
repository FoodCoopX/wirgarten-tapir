import datetime

from tapir.configuration.models import TapirParameter
from tapir.deliveries.config import (
    DELIVERY_DONATION_MODE_ALWAYS_POSSIBLE,
    DELIVERY_DONATION_MODE_DISABLED,
)
from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.services.payments_help_text_settings_builder import (
    PaymentsHelpTextSettingsBuilder,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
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
                "delivery_donation_enabled": False,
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

    def test_buildSettings_donationPossible_donationEnabled(self):
        self.set_parameter(
            ParameterKeys.DELIVERY_DONATION_MODE, DELIVERY_DONATION_MODE_ALWAYS_POSSIBLE
        )

        settings = PaymentsHelpTextSettingsBuilder.build_settings(
            member=MemberFactory.create(), cache={}
        )

        self.assertTrue(settings["delivery_donation_enabled"])
