import datetime

from django.conf import settings
from django.template.defaultfilters import linebreaksbr
from django.utils.html import escape, format_html
from django.utils.safestring import mark_safe
from tapir.mail.models import StaticSegmentRecipient

from tapir.bakery.models import Bread
from tapir.bakery.services.bread_delivery_context_service import (
    BreadDeliveryContextService,
)
from tapir.bakery.services.bread_picture_url_service import BreadPictureUrlService
from tapir.bakery.services.direct_order_limit_service import (
    DayDirectOrderLimits,
    DirectOrderLimitService,
)
from tapir.deliveries.services.joker_management_service import JokerManagementService
from tapir.deliveries.services.joker_wording_service import JokerWordingService
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.pickup_locations.services.pickup_location_delivery_day_service import (
    PickupLocationDeliveryDayService,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_from_cache_or_compute, week_to_monday
from tapir.wirgarten.constants import OPTIONS_WEEKDAYS
from tapir.wirgarten.models import Member
from tapir.wirgarten.utils import format_date, get_today


class BreadMailTokenService:
    NOT_APPLICABLE = "Keine Angabe"
    BREADS_NOT_SET_YET = "Brote noch nicht festgelegt"
    NO_BREADS_OFFERED = "Keine Brotsorten zur Auswahl"
    PICTURE_WIDTH = 160

    @classmethod
    def breads_this_week(
        cls, recipient: Member | StaticSegmentRecipient, cache: dict
    ) -> str:
        return cls._build_token(recipient=recipient, weeks_from_now=0, cache=cache)

    @classmethod
    def breads_next_week(
        cls, recipient: Member | StaticSegmentRecipient, cache: dict
    ) -> str:
        return cls._build_token(recipient=recipient, weeks_from_now=1, cache=cache)

    @classmethod
    def _build_token(
        cls,
        recipient: Member | StaticSegmentRecipient,
        weeks_from_now: int,
        cache: dict,
    ) -> str:
        if not isinstance(recipient, Member):
            return cls.NOT_APPLICABLE

        year, delivery_week, _ = (
            get_today(cache=cache) + datetime.timedelta(weeks=weeks_from_now)
        ).isocalendar()

        if recipient.id not in TapirCache.get_member_ids_with_bread_delivery_in_week(
            cache=cache, year=year, delivery_week=delivery_week
        ):
            return cls.NOT_APPLICABLE

        reference_date = BreadDeliveryContextService.get_reference_date(
            year, delivery_week, cache=cache
        )
        if JokerManagementService.does_member_have_a_joker_in_week(
            member_id=recipient.id, reference_date=reference_date, cache=cache
        ):
            joker_term = JokerWordingService.get_wording(cache=cache).singular
            return f"{joker_term} genommen, keine Brotlieferung"

        pickup_location_id = (
            MemberPickupLocationGetter.get_member_pickup_location_id_from_cache(
                member_id=recipient.id, reference_date=reference_date, cache=cache
            )
        )
        delivery_day = PickupLocationDeliveryDayService.get_delivery_day(
            pickup_location_id=pickup_location_id, cache=cache
        )
        if delivery_day is None:
            return cls.NOT_APPLICABLE

        breads = TapirCache.get_active_breads_by_delivery_day(
            cache=cache, year=year, delivery_week=delivery_week
        ).get(delivery_day, [])
        if not breads:
            return cls.BREADS_NOT_SET_YET

        limits = cls._get_direct_order_limits_for_day(
            year=year,
            delivery_week=delivery_week,
            delivery_day=delivery_day,
            cache=cache,
        )
        breads = [bread for bread in breads if limits.is_offered_to_members(bread.id)]
        if not breads:
            return cls.NO_BREADS_OFFERED

        delivery_date = week_to_monday(year, delivery_week) + datetime.timedelta(
            days=delivery_day
        )
        return cls._format(delivery_date=delivery_date, breads=breads)

    @staticmethod
    def _get_direct_order_limits_for_day(
        year: int, delivery_week: int, delivery_day: int, cache: dict
    ) -> DayDirectOrderLimits:
        limits_by_day = get_from_cache_or_compute(
            cache, "bread_mail_token_direct_order_limits_by_day", lambda: {}
        )
        return get_from_cache_or_compute(
            limits_by_day,
            (year, delivery_week, delivery_day),
            lambda: DirectOrderLimitService.get_limits_for_day(
                year=year,
                delivery_week=delivery_week,
                delivery_day=delivery_day,
                cache=cache,
            ),
        )

    @classmethod
    def _format(cls, delivery_date: datetime.date, breads: list[Bread]) -> str:
        day = f"{OPTIONS_WEEKDAYS[delivery_date.weekday()][1]}, {format_date(delivery_date)}"
        return (
            escape(day)
            + "<br><br>"
            + "<br>".join(cls._format_bread(bread=bread) for bread in breads)
        )

    @classmethod
    def _format_bread(cls, bread: Bread) -> str:
        rows = [
            format_html(
                '<tr><td style="font-size:1.4em;font-weight:bold;">{}</td>'
                '<td style="text-align:right;font-style:italic;white-space:nowrap;">{} g</td></tr>',
                bread.name,
                f"{bread.weight:g}".replace(".", ","),
            )
        ]
        picture_and_description = cls._format_picture_and_description(bread=bread)
        if picture_and_description:
            rows.append(
                format_html(
                    '<tr><td colspan="2" style="padding-top:8px;">{}</td></tr>',
                    picture_and_description,
                )
            )
        if bread.ingredients_text:
            rows.append(
                format_html(
                    '<tr><td colspan="2" style="padding-top:8px;"><b>Zutaten:</b> {}</td></tr>',
                    linebreaksbr(bread.ingredients_text),
                )
            )
        return format_html(
            '<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
            'style="width:100%;max-width:600px;border-collapse:collapse;">{}</table>',
            mark_safe("".join(rows)),
        )

    @classmethod
    def _format_picture_and_description(cls, bread: Bread) -> str:
        description = linebreaksbr(bread.description)
        if not bread.picture:
            return description
        picture = cls._format_picture(bread=bread)
        if not bread.description:
            return picture
        return format_html(
            '<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
            'style="border-collapse:collapse;"><tr>'
            '<td style="vertical-align:top;padding-right:12px;">{}</td>'
            '<td style="vertical-align:top;">{}</td>'
            "</tr></table>",
            picture,
            description,
        )

    @classmethod
    def _format_picture(cls, bread: Bread) -> str:
        url = settings.SITE_URL + BreadPictureUrlService.get_url(bread=bread)
        return format_html(
            '<img src="{}" alt="{}" width="{}" '
            'style="width:{}px;max-width:100%;height:auto;border-radius:6px;">',
            url,
            bread.name,
            cls.PICTURE_WIDTH,
            cls.PICTURE_WIDTH,
        )
