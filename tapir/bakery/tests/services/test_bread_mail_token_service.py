import datetime
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from tapir.mail.models import StaticSegmentRecipient

from tapir.bakery.models import Bread
from tapir.bakery.services.bread_mail_token_service import BreadMailTokenService
from tapir.bakery.tests.factories import (
    AvailableBreadsForDeliveryDayFactory,
    BreadDeliveryFactory,
    BreadFactory,
    BreadSpecificsPerDeliveryDayFactory,
    BreadSubscriptionFactory,
)
from tapir.deliveries.config import JOKER_TERM_PAUSE
from tapir.wirgarten.models import Member, PickupLocation
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    MemberPickupLocationFactory,
    PickupLocationFactory,
    PickupLocationOpeningTimesFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone

YEAR = 2026
THIS_WEEK = 11  # Monday 2026-03-09
NEXT_WEEK = 12


class TestBreadMailTokenService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(2026, 3, 9, 12, 0))

    @staticmethod
    def _create_pickup_location(delivery_day: int) -> PickupLocation:
        pickup_location = PickupLocationFactory.create()
        PickupLocationOpeningTimesFactory.create(
            pickup_location=pickup_location, day_of_week=delivery_day
        )
        return pickup_location

    @staticmethod
    def _create_member_with_bread_delivery(
        pickup_location: PickupLocation | None,
        week: int = THIS_WEEK,
        joker_taken: bool = False,
    ) -> Member:
        delivery = BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=week,
            subscription=BreadSubscriptionFactory.create(),
            pickup_location=pickup_location,
            joker_taken=joker_taken,
            bread=None,
        )
        return delivery.subscription.member

    @staticmethod
    def _bake(
        name: str,
        delivery_day: int,
        description: str = "",
        ingredients_text: str = "",
        weight: float = 500,
        week: int = THIS_WEEK,
        is_active: bool = True,
    ) -> Bread:
        bread = BreadFactory.create(
            name=name,
            description=description,
            ingredients_text=ingredients_text,
            weight=weight,
            is_active=is_active,
        )
        AvailableBreadsForDeliveryDayFactory.create(
            year=YEAR, delivery_week=week, delivery_day=delivery_day, bread=bread
        )
        return bread

    @staticmethod
    def _expected_bread(name: str, weight: str = "500", rows: str = "") -> str:
        return (
            '<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
            'style="width:100%;max-width:600px;border-collapse:collapse;">'
            f'<tr><td style="font-size:1.4em;font-weight:bold;">{name}</td>'
            '<td style="text-align:right;font-style:italic;white-space:nowrap;">'
            f"{weight} g</td></tr>"
            f"{rows}</table>"
        )

    @staticmethod
    def _expected_row(content: str) -> str:
        return f'<tr><td colspan="2" style="padding-top:8px;">{content}</td></tr>'

    def _create_member_and_bread_with_picture(
        self, description: str
    ) -> tuple[Member, Bread]:
        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, ignore_errors=True)
        pictures_override = override_settings(MEDIA_ROOT=media_root)
        pictures_override.enable()
        self.addCleanup(pictures_override.disable)
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = self._create_member_with_bread_delivery(
            pickup_location=pickup_location
        )
        bread = self._bake(name="Roggenbrot", delivery_day=1, description=description)
        bread.picture = SimpleUploadedFile("roggen.png", b"fake-image-bytes")
        bread.save()
        return member, bread

    @staticmethod
    def _expected_picture(bread: Bread) -> str:
        file_name = bread.picture.name.rsplit("/", 1)[-1]
        return (
            f'<img src="https://tapir.example.org/bakery/breads/{bread.id}/picture/?v={file_name}" '
            'alt="Roggenbrot" width="160" '
            'style="width:160px;max-width:100%;height:auto;border-radius:6px;">'
        )

    def test_breadsThisWeek_default_returnsDayAndBreadsSortedByName(self):
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = self._create_member_with_bread_delivery(
            pickup_location=pickup_location
        )
        self._bake(
            name="Roggenbrot",
            delivery_day=1,
            description="Kräftig",
            ingredients_text="ROGGENmehl 80%,\nSalz",
            weight=1000,
        )
        self._bake(
            name="Dinkelkruste",
            delivery_day=1,
            description="Mild & locker",
            ingredients_text="DINKELmehl",
            weight=750.5,
        )

        self.assertEqual(
            "Dienstag, 10.03.2026<br><br>"
            + self._expected_bread(
                name="Dinkelkruste",
                weight="750,5",
                rows=self._expected_row("Mild &amp; locker")
                + self._expected_row("<b>Zutaten:</b> DINKELmehl"),
            )
            + "<br>"
            + self._expected_bread(
                name="Roggenbrot",
                weight="1000",
                rows=self._expected_row("Kräftig")
                + self._expected_row("<b>Zutaten:</b> ROGGENmehl 80%,<br>Salz"),
            ),
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    def test_breadsThisWeek_breadWithoutDescriptionNorIngredients_showsOnlyNameAndWeight(
        self,
    ):
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = self._create_member_with_bread_delivery(
            pickup_location=pickup_location
        )
        self._bake(name="Roggenbrot", delivery_day=1)

        self.assertEqual(
            "Dienstag, 10.03.2026<br><br>" + self._expected_bread(name="Roggenbrot"),
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    def test_breadsThisWeek_breadBakedOnAnotherDay_isNotListed(self):
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = self._create_member_with_bread_delivery(
            pickup_location=pickup_location
        )
        self._bake(name="Roggenbrot", delivery_day=1)
        self._bake(name="Dinkelkruste", delivery_day=3)

        self.assertEqual(
            "Dienstag, 10.03.2026<br><br>" + self._expected_bread(name="Roggenbrot"),
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    def test_breadsThisWeek_inactiveBread_isNotListed(self):
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = self._create_member_with_bread_delivery(
            pickup_location=pickup_location
        )
        self._bake(name="Roggenbrot", delivery_day=1)
        self._bake(name="Dinkelkruste", delivery_day=1, is_active=False)

        self.assertEqual(
            "Dienstag, 10.03.2026<br><br>" + self._expected_bread(name="Roggenbrot"),
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    @override_settings(SITE_URL="https://tapir.example.org")
    def test_breadsThisWeek_breadWithPicture_showsThePictureNextToTheDescription(
        self,
    ):
        member, bread = self._create_member_and_bread_with_picture(
            description="Kräftig"
        )

        self.assertEqual(
            "Dienstag, 10.03.2026<br><br>"
            + self._expected_bread(
                name="Roggenbrot",
                rows=self._expected_row(
                    '<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
                    'style="border-collapse:collapse;"><tr>'
                    '<td style="vertical-align:top;padding-right:12px;">'
                    + self._expected_picture(bread=bread)
                    + '</td><td style="vertical-align:top;">Kräftig</td></tr></table>'
                ),
            ),
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    @override_settings(SITE_URL="https://tapir.example.org")
    def test_breadsThisWeek_breadWithPictureButNoDescription_showsOnlyThePicture(
        self,
    ):
        member, bread = self._create_member_and_bread_with_picture(description="")

        self.assertEqual(
            "Dienstag, 10.03.2026<br><br>"
            + self._expected_bread(
                name="Roggenbrot",
                rows=self._expected_row(self._expected_picture(bread=bread)),
            ),
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    def test_breadsThisWeek_breadNotOfferedToMembers_isNotListed(self):
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = self._create_member_with_bread_delivery(
            pickup_location=pickup_location
        )
        self._bake(name="Roggenbrot", delivery_day=1)
        held_back = self._bake(name="Dinkelkruste", delivery_day=1)
        BreadSpecificsPerDeliveryDayFactory.create(
            year=YEAR,
            delivery_week=THIS_WEEK,
            delivery_day=1,
            bread=held_back,
            fixed_pieces=10,
            min_remaining_pieces=10,
        )

        self.assertEqual(
            "Dienstag, 10.03.2026<br><br>" + self._expected_bread(name="Roggenbrot"),
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    def test_breadsThisWeek_recipientIsNotAMember_returnsNotApplicable(self):
        self.assertEqual(
            BreadMailTokenService.NOT_APPLICABLE,
            BreadMailTokenService.breads_this_week(
                recipient=StaticSegmentRecipient(email="extern@example.com"),
                cache={},
            ),
        )

    def test_breadsThisWeek_memberWithoutBreadDelivery_returnsNotApplicable(self):
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = MemberFactory.create()
        MemberPickupLocationFactory.create(
            member=member,
            pickup_location=pickup_location,
            valid_from=datetime.date(2000, 1, 1),
        )
        self._bake(name="Roggenbrot", delivery_day=1)

        self.assertEqual(
            BreadMailTokenService.NOT_APPLICABLE,
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    def test_breadsThisWeek_jokerTaken_returnsJokerTaken(self):
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = self._create_member_with_bread_delivery(
            pickup_location=pickup_location, joker_taken=True
        )
        self._bake(name="Roggenbrot", delivery_day=1)

        self.assertEqual(
            "Joker genommen, keine Brotlieferung",
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    def test_breadsThisWeek_jokerTakenWithTermPause_returnsPauseTaken(self):
        self._set_parameter(ParameterKeys.JOKERS_TERM, JOKER_TERM_PAUSE)
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = self._create_member_with_bread_delivery(
            pickup_location=pickup_location, joker_taken=True
        )
        self._bake(name="Roggenbrot", delivery_day=1)

        self.assertEqual(
            "Pause genommen, keine Brotlieferung",
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    def test_breadsThisWeek_memberWithoutPickupLocation_returnsNotApplicable(self):
        member = self._create_member_with_bread_delivery(pickup_location=None)

        self.assertEqual(
            BreadMailTokenService.NOT_APPLICABLE,
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    def test_breadsThisWeek_noBreadsBakedYet_returnsBreadsNotSetYet(self):
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = self._create_member_with_bread_delivery(
            pickup_location=pickup_location
        )

        self.assertEqual(
            BreadMailTokenService.BREADS_NOT_SET_YET,
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )

    def test_breadsNextWeek_default_usesNextWeeksPickupLocationAndBreads(self):
        old_pickup_location = self._create_pickup_location(delivery_day=1)
        new_pickup_location = self._create_pickup_location(delivery_day=3)
        member = self._create_member_with_bread_delivery(
            pickup_location=old_pickup_location, week=NEXT_WEEK
        )
        MemberPickupLocationFactory.create(
            member=member,
            pickup_location=new_pickup_location,
            valid_from=datetime.date(2026, 3, 16),
        )
        self._bake(name="Roggenbrot", delivery_day=1, week=NEXT_WEEK)
        self._bake(name="Dinkelkruste", delivery_day=3, week=NEXT_WEEK)
        self._bake(name="Vollkornbrot", delivery_day=3)

        self.assertEqual(
            "Donnerstag, 19.03.2026<br><br>"
            + self._expected_bread(name="Dinkelkruste"),
            BreadMailTokenService.breads_next_week(recipient=member, cache={}),
        )

    def test_breadsThisWeek_noBakedBreadOfferedToMembers_saysSo(self):
        pickup_location = self._create_pickup_location(delivery_day=1)
        member = self._create_member_with_bread_delivery(
            pickup_location=pickup_location
        )
        bread = self._bake(name="Cafébrot", delivery_day=1)
        bread.max_pieces = 10
        bread.min_remaining_pieces = 10
        bread.save()

        self.assertEqual(
            "Keine Brotsorten zur Auswahl",
            BreadMailTokenService.breads_this_week(recipient=member, cache={}),
        )
