import datetime

from django.db.models import QuerySet

from tapir.deliveries.models import Joker
from tapir.deliveries.services.members_with_delivery_in_week_getter import (
    MembersWithDeliveryInWeekGetter,
)
from tapir.generic_exports.services.export_segment_manager import ExportSegment
from tapir.generic_exports.services.member_column_provider import MemberColumnProvider
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_monday
from tapir.wirgarten.models import Subscription
from tapir.wirgarten.service.member import (
    annotate_member_queryset_with_coop_shares_total_value,
    annotate_member_queryset_with_monthly_payment,
)
from tapir.wirgarten.service.get_next_delivery_date import get_next_delivery_date
from tapir.wirgarten.utils import (
    get_now,
    get_today,
    legal_status_is_cooperative,
    legal_status_is_association,
)


class MemberSegmentProvider:
    SEGMENT_ID_ALL_MEMBERS = "members.all"
    SEGMENT_ID_WITH_HOME_DELIVERY_THIS_WEEK = "members.with_home_delivery_this_week"
    SEGMENT_ID_WITH_CANCELLED_SHARES_IN_PREVIOUS_YEAR = (
        "members.with_cancelled_shares_in_previous_year"
    )

    @classmethod
    def get_member_segments(cls):
        return [
            ExportSegment(
                id=cls.SEGMENT_ID_ALL_MEMBERS,
                display_name="Alle Mitglieder",
                description="Alle Mitglieder, "
                "egal ob mit Abo oder nicht, solange sie Genossenschaftsanteile haben",
                get_queryset=cls.get_queryset_all_members_with_shares,
                get_available_columns=MemberColumnProvider.get_member_columns,
            ),
            ExportSegment(
                id="members.with_subscription",
                display_name="Mitglieder mit Abo",
                description="Alle Menschen die ein aktives Abo haben, "
                "egal ob sie Mitglied sind oder nicht ",
                get_queryset=cls.get_queryset_all_members_with_subscription,
                get_available_columns=MemberColumnProvider.get_member_columns,
            ),
            ExportSegment(
                id="members.with_used_joker",
                display_name="Mitglieder mit Joker",
                description="Alle Mitglieder die in dem angegebenen Jahr mindestens ein Joker eingesetzt haben",
                get_queryset=cls.get_queryset_members_with_joker_used,
                get_available_columns=MemberColumnProvider.get_member_columns,
            ),
            ExportSegment(
                id="members.with_contract_since_more_than_one_year_but_no_coop_share",
                display_name="Mitglieder die ein Vertrag seit über einem Jahr haben aber noch kein Geno-Anteil",
                description="",
                get_queryset=cls.get_queryset_members_with_contract_since_more_than_one_year_but_no_coop_share,
                get_available_columns=MemberColumnProvider.get_member_columns,
            ),
            ExportSegment(
                id=cls.SEGMENT_ID_WITH_CANCELLED_SHARES_IN_PREVIOUS_YEAR,
                display_name="Mitglieder mit gekündigte Anteile im Vorjahr",
                description="",
                get_queryset=cls.get_queryset_members_with_cancelled_shares_in_previous_year,
                get_available_columns=MemberColumnProvider.get_member_columns,
            ),
            ExportSegment(
                id=cls.SEGMENT_ID_WITH_HOME_DELIVERY_THIS_WEEK,
                display_name="Mitglieder mit Hauslieferung diese Woche",
                description="Alle Mitglieder, die in der Kalenderwoche (Mo–So) des Exports "
                "an einen Hauslieferungs-Abholort beliefert werden, ohne Joker und Spenden. "
                "Der Export sollte am Montag vor der ersten Lieferung laufen.",
                get_queryset=cls.get_queryset_members_with_home_delivery_this_week,
                get_available_columns=MemberColumnProvider.get_member_columns,
            ),
        ]

    @classmethod
    def get_queryset_all_members_with_shares(
        cls, reference_datetime: datetime.datetime
    ) -> QuerySet:
        from tapir.wirgarten.models import Member

        cache = {}
        if legal_status_is_cooperative(cache=cache):
            members = annotate_member_queryset_with_coop_shares_total_value(
                Member.objects.all(), reference_date=reference_datetime.date()
            )
            return members.filter(coop_shares_total_value__gt=0).order_by("member_no")
        elif legal_status_is_association(cache=cache):
            members_ids_with_a_membership = [
                member.id
                for member in Member.objects.all()
                if TapirCache.get_member_association_membership_at_date(
                    member=member, reference_date=reference_datetime.date(), cache=cache
                )
                is not None
            ]
            return Member.objects.filter(id__in=members_ids_with_a_membership)

        return Member.objects.all()

    @classmethod
    def get_queryset_all_members_with_subscription(
        cls, reference_datetime: datetime.datetime
    ) -> QuerySet:
        from tapir.wirgarten.models import Member

        members = annotate_member_queryset_with_monthly_payment(
            Member.objects.all(), reference_datetime.date()
        )
        return members.filter(monthly_payment__gt=0).order_by("member_no")

    @classmethod
    def get_queryset_members_with_joker_used(
        cls, reference_datetime: datetime.datetime
    ) -> QuerySet:
        from tapir.wirgarten.models import Member

        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=reference_datetime.date(), cache={}
        )
        member_ids = Joker.objects.filter(
            date__gte=growing_period.start_date,
            date__lte=reference_datetime.date(),
        ).values_list("member_id")

        return Member.objects.filter(id__in=member_ids).order_by("member_no").distinct()

    @classmethod
    def get_queryset_members_with_contract_since_more_than_one_year_but_no_coop_share(
        cls, reference_datetime: datetime.datetime | None = None
    ):
        from tapir.wirgarten.models import Member

        cache = {}

        if reference_datetime is None:
            reference_datetime = get_now(cache=cache)

        members = annotate_member_queryset_with_coop_shares_total_value(
            queryset=Member.objects.all(),
            reference_date=reference_datetime.date(),
            cache=cache,
        )

        members_without_share = members.filter(coop_shares_total_value=0)

        today = get_today(cache=cache)
        one_year_ago = today.replace(year=today.year - 1)
        subscriptions_older_than_a_year = Subscription.objects.filter(
            start_date__lt=one_year_ago
        )

        members_without_share_and_with_an_old_subscription = (
            members_without_share.filter(
                id__in=set(
                    subscriptions_older_than_a_year.values_list("member_id", flat=True)
                )
            ).distinct()
        )

        members_with_an_active_subscription = (
            annotate_member_queryset_with_monthly_payment(
                queryset=Member.objects.all(), reference_date=reference_datetime.date()
            ).filter(monthly_payment__gt=0)
        )

        return Member.objects.filter(
            id__in=set(
                members_without_share_and_with_an_old_subscription.values_list(
                    "id", flat=True
                )
            )
        ).filter(
            id__in=set(members_with_an_active_subscription.values_list("id", flat=True))
        )

    @classmethod
    def get_queryset_members_with_cancelled_shares_in_previous_year(
        cls, reference_datetime: datetime.datetime
    ):
        from tapir.wirgarten.models import CoopShareTransaction, Member

        return (
            Member.objects.filter(
                coopsharetransaction__transaction_type=CoopShareTransaction.CoopShareTransactionType.CANCELLATION,
                coopsharetransaction__valid_at__year=reference_datetime.year - 1,
            )
            .distinct()
            .order_by("member_no")
        )

    @classmethod
    def get_queryset_members_with_home_delivery_this_week(
        cls, reference_datetime: datetime.datetime
    ) -> QuerySet:
        from tapir.wirgarten.models import Member

        cache = {}
        delivery_date = get_next_delivery_date(
            reference_date=get_monday(reference_datetime.date()), cache=cache
        )
        members_with_delivery = (
            MembersWithDeliveryInWeekGetter.get_members_with_delivery_in_week(
                product_type=None,
                reference_date=reference_datetime.date(),
                cache=cache,
            )
        )
        member_ids = [
            member_id
            for member_id in members_with_delivery.values_list("id", flat=True)
            if cls._is_member_at_home_delivery_location(
                member_id=member_id, reference_date=delivery_date, cache=cache
            )
        ]
        return Member.objects.filter(id__in=member_ids).order_by("member_no")

    @staticmethod
    def _is_member_at_home_delivery_location(
        member_id: str, reference_date: datetime.date, cache: dict
    ) -> bool:
        pickup_location_id = (
            MemberPickupLocationGetter.get_member_pickup_location_id_from_cache(
                member_id=member_id, reference_date=reference_date, cache=cache
            )
        )
        if pickup_location_id is None:
            return False
        return TapirCache.get_pickup_location_by_id(
            cache=cache, pickup_location_id=pickup_location_id
        ).is_home_delivery
