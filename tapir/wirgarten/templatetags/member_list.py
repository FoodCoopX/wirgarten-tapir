from django import template

from tapir.coop.services.member_number_service import MemberNumberService
from tapir.wirgarten.models import Member
from tapir.wirgarten.utils import get_today

register = template.Library()


@register.simple_tag()
def formatted_member_number(member: Member, cache=None):
    if cache is None:
        cache = {}
    return (
        MemberNumberService.format_member_number_if_displayed(
            member=member, reference_date=get_today(cache=cache), cache=cache
        )
        or "-"
    )
