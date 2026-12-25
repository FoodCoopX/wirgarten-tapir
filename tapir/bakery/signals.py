from django.conf import settings
from django.db.models.signals import pre_delete
from django.dispatch import receiver

from tapir.bakery.models import BreadDelivery
from tapir.bakery.services.bread_choice_release_service import (
    BreadChoiceReleaseService,
)
from tapir.wirgarten.models import Subscription
from tapir.wirgarten.utils import get_today


@receiver(pre_delete, sender=Subscription)
def release_bread_choices_of_deleted_subscription(instance, **kwargs):
    """
    A contract changed before it started is deleted, and its bread slots with
    it, while its choices can move to the contract replacing it.
    """
    if not settings.BAKERY_ENABLED:
        return
    BreadChoiceReleaseService.release(
        BreadDelivery.objects.filter(subscription=instance), today=get_today(cache={})
    )
