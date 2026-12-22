from django.db.models import QuerySet

from tapir.pickup_locations.services.public_pickup_locations_provider import (
    PublicPickupLocationProvider,
)
from tapir.waiting_list.services.waiting_list_entry_confirmation_applier import (
    WaitingListEntryConfirmationApplier,
)
from tapir.wirgarten.models import PickupLocation, WaitingListEntry


class HiddenPickupLocationWishesProvider:
    @classmethod
    def get_hidden_pickup_location_wishes(
        cls, waiting_list_entry: WaitingListEntry, cache: dict
    ) -> QuerySet[PickupLocation]:
        hidden_pickup_locations = PickupLocation.objects.filter(
            id__in=waiting_list_entry.pickup_location_wishes.values("pickup_location"),
            hidden_in_bestell_wizard=True,
        )
        if not hidden_pickup_locations.exists():
            return hidden_pickup_locations

        return PublicPickupLocationProvider.get_pickup_locations_available_for_members(
            cache=cache,
            include_hidden_in_bestell_wizard=True,
            reference_date=WaitingListEntryConfirmationApplier.get_contract_start_date(
                waiting_list_entry=waiting_list_entry, cache=cache
            ),
        ).filter(id__in=hidden_pickup_locations.values("id"))
