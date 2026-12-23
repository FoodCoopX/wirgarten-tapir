import datetime
from decimal import Decimal

from tapir.deliveries.config import JOKER_TERM_PAUSE
from tapir.deliveries.tests.factories import JokerFactory
from tapir.payments.models import MemberCredit
from tapir.payments.services.joker_credit_creator import JokerCreditCreator
from tapir.payments.tests.factories import MemberCreditFactory
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.constants import WEEKLY
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    ProductFactory,
    ProductPriceFactory,
    MemberFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestJokerCreditCreator(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

        cls.product = ProductFactory.create(type__delivery_cycle=WEEKLY[0])
        ProductPriceFactory.create(
            product=cls.product,
            valid_from=datetime.date(year=2020, month=1, day=1),
            price=10,
        )
        cls._set_parameter(
            key=ParameterKeys.PAYMENT_INTENDED_USE_JOKER_CREDIT, value="test_pattern"
        )
        cls._set_parameter(key=ParameterKeys.DELIVERY_DAY, value=5)

    def setUp(self) -> None:
        super().setUp()
        self.member = MemberFactory.create()
        SubscriptionFactory.create(
            member=self.member,
            product=self.product,
            quantity=2,
            period__start_date=datetime.date(year=2020, month=1, day=1),
        )

    def test_createCreditsForJokers_noJoker_doesNothing(self):
        JokerCreditCreator.create_credits_for_jokers(
            reference_date=datetime.date.today(), cache={}
        )

        self.assertEqual(0, MemberCredit.objects.count())
        self.assertEqual(0, Payment.objects.count())

    def test_createCreditsForJokers_jokerHasNoCreditAndCantBeCancelled_createsCredit(
        self,
    ):
        joker = JokerFactory.create(
            member=self.member, date=datetime.date(year=2020, month=1, day=15)
        )

        JokerCreditCreator.create_credits_for_jokers(
            reference_date=datetime.date(year=2020, month=3, day=1), cache={}
        )

        self.assertEqual(1, MemberCredit.objects.count())
        credit = MemberCredit.objects.get()
        self.assertEqual(self.member, credit.member)
        self.assertEqual(joker, credit.joker)
        self.assertEqual(
            Decimal("4.53"), credit.amount
        )  # 10€ * 2 (quantity) * 12 (month) / 53 (weeks in 2020) = 4.53
        self.assertEqual(datetime.date(year=2020, month=3, day=31), credit.due_date)
        self.assertEqual("test_pattern", credit.purpose)
        self.assertEqual(
            "Joker eingesetzt für die Abholung/Lieferung am 18.01.2020\n"
            "Berechnung der Gutschrift:\n"
            f"{self.product.name}: 10,00 € monatlich × 12 ÷ 53 Wochen × 2 Anteile = 4,53 €\n"
            "Summe: 4,53 €",
            credit.comment,
        )
        self.assertEqual("Joker", credit.source)
        self.assertIsNotNone(credit.settled_on)
        self.assertEqual(1, Payment.objects.count())
        payout = Payment.objects.get()
        self.assertEqual(Decimal("-4.53"), payout.amount)
        self.assertEqual("Auszahlung", payout.type)
        self.assertEqual(credit.due_date, payout.due_date)

    def test_createCreditsForJokers_termPause_commentSaysPauseEingelegt(self):
        self._set_parameter(ParameterKeys.JOKERS_TERM, JOKER_TERM_PAUSE)
        JokerFactory.create(
            member=self.member, date=datetime.date(year=2020, month=1, day=15)
        )

        JokerCreditCreator.create_credits_for_jokers(
            reference_date=datetime.date(year=2020, month=3, day=1), cache={}
        )

        credit = MemberCredit.objects.get()
        self.assertTrue(
            credit.comment.startswith(
                "Pause eingelegt für die Abholung/Lieferung am 18.01.2020\n"
            )
        )

    def test_createCreditsForJokers_jokerAlreadyHasCredit_dontCreateCredit(
        self,
    ):
        joker = JokerFactory.create(
            member=self.member, date=datetime.date(year=2020, month=1, day=15)
        )
        MemberCreditFactory.create(member=self.member, joker=joker)

        JokerCreditCreator.create_credits_for_jokers(
            reference_date=datetime.date(year=2020, month=3, day=1), cache={}
        )

        self.assertEqual(1, MemberCredit.objects.count())

    def test_createCreditsForJokers_jokerHasNoCreditButCanStillBeCancelled_dontCreateCredit(
        self,
    ):
        JokerFactory.create(
            member=self.member, date=datetime.date(year=2020, month=1, day=15)
        )

        JokerCreditCreator.create_credits_for_jokers(
            reference_date=datetime.date(year=2020, month=1, day=5), cache={}
        )

        self.assertFalse(MemberCredit.objects.exists())

    def test_createCreditsForJokers_creatingCreditsDisabled_dontCreateCredit(self):
        JokerFactory.create(
            member=self.member, date=datetime.date(year=2020, month=1, day=15)
        )
        cache = {}
        mock_parameter_value(
            cache=cache, key=ParameterKeys.JOKERS_CREATE_MEMBER_CREDITS, value=False
        )

        JokerCreditCreator.create_credits_for_jokers(
            reference_date=datetime.date(year=2020, month=3, day=1), cache=cache
        )

        self.assertFalse(MemberCredit.objects.exists())
