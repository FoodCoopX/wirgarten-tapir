import csv
import datetime
import io
import re
from decimal import Decimal

from apps.commissioning.errors import ShareImportFileAlreadyUsed
from apps.commissioning.models import (
    DeliveryStation,
    DeliveryStationDay,
    ExternalCodeMapping,
    Share,
    ShareImportBatch,
    SharesDeliveryDay,
    ShareType,
    ShareTypeVariation,
    ShareTypeVariationGrossPrice,
)
from apps.commissioning.models.choices import (
    DeliveryCycleOptions,
    ShareTypeVariationSizeOptions,
)
from apps.commissioning.models.managers import active_on_date_q
from apps.commissioning.services import ShareImportService
from apps.commissioning.viewsets.choices_models_viewsets import (
    SharesDeliveryDayViewSet,
)
from apps.commissioning.viewsets.delivery_viewsets import (
    DeliveryStationDayViewSet,
    DeliveryStationViewSet,
)
from apps.commissioning.viewsets.imports_viewsets import ExternalCodeMappingViewSet
from apps.commissioning.viewsets.shares_viewsets import (
    ShareTypeVariationViewSet,
    ShareTypeViewSet,
)
from apps.commissioning.viewsets.variation_prices_and_weights_viewsets import (
    ShareTypeVariationGrossPriceViewSet,
)
from apps.shared.tenants.models import Tenant
from apps.shared.tenants.viewsets import TenantViewSet
from django.db import connection
from django.utils import timezone

from tapir.configuration.parameter import get_parameter_value

from tapir.deliveries.services.pick_list_builder import PickListBuilder
from tapir.jasmin_integration.exceptions import JasminSynchronisationException
from tapir.jasmin_integration.jasmin_api_client import JasminApiClient
from tapir.pickup_locations.services.pickup_location_delivery_day_service import (
    PickupLocationDeliveryDayService,
)
from tapir.products.services.tax_rate_service import TaxRateService
from tapir.subscriptions.services.delivery_price_calculator import (
    DeliveryPriceCalculator,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_monday
from tapir.wirgarten.constants import (
    NO_DELIVERY,
    WEEKLY,
    ODD_WEEKS,
    EVEN_WEEKS,
    EVERY_FOUR_WEEKS,
)
from tapir.wirgarten.models import (
    LocationRoute,
    PickupLocation,
    PickupLocationOpeningTime,
    ProductType,
    Product,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.get_next_delivery_date import get_next_delivery_date
from tapir.wirgarten.service.products import get_product_price
from tapir.wirgarten.utils import get_now

__all__ = ["JasminSynchronisationService", "JasminSynchronisationException"]


class JasminSynchronisationService:
    TAPIR_TO_JASMIN_DELIVERY_CYCLE_MAP = {
        WEEKLY[0]: DeliveryCycleOptions.WEEKLY,
        ODD_WEEKS[0]: DeliveryCycleOptions.ODD_WEEKS,
        EVEN_WEEKS[0]: DeliveryCycleOptions.EVEN_WEEKS,
        EVERY_FOUR_WEEKS[0]: DeliveryCycleOptions.ALL_FOUR_WEEKS,
    }

    KEYWORD_TO_JASMIN_SIZE_MAP = {
        "klein": ShareTypeVariationSizeOptions.S,
        "mittel": ShareTypeVariationSizeOptions.M,
        "normal": ShareTypeVariationSizeOptions.M,
        "standard": ShareTypeVariationSizeOptions.M,
        "groß": ShareTypeVariationSizeOptions.L,
        "ganz": ShareTypeVariationSizeOptions.FULL,
        "halb": ShareTypeVariationSizeOptions.HALF,
    }

    # Matched as whole, case-sensitive words of the product name: "L-Ernteanteil"
    SIZE_TOKEN_TO_JASMIN_SIZE = {
        size.value: size
        for size in [
            ShareTypeVariationSizeOptions.XS,
            ShareTypeVariationSizeOptions.S,
            ShareTypeVariationSizeOptions.M,
            ShareTypeVariationSizeOptions.L,
            ShareTypeVariationSizeOptions.XL,
            ShareTypeVariationSizeOptions.XXL,
        ]
    }

    NUMBER_OF_DELIVERIES_TO_SYNCHRONISE = 6

    @classmethod
    def synchronise_everything(cls, user) -> list[str]:
        """Writes go through Jasmin's API as the given user, see JasminApiClient.

        Returns warnings about deliveries that couldn't be transferred."""
        cache = {}
        api = JasminApiClient(user=user)
        # Objects that don't exist in Tapir anymore stop being valid from the week
        # of the next delivery on, or later if Jasmin doesn't allow changes to that
        # week anymore.
        changes_monday = cls.get_first_changeable_monday(
            get_monday(get_next_delivery_date(cache=cache))
        )

        cls.synchronise_tenant(api, cache=cache)
        cls.synchronise_pickup_locations(api)
        cls.synchronise_product_types(api, changes_monday=changes_monday)
        cls.synchronise_products(api, changes_monday=changes_monday)
        cls.synchronise_product_prices(api, cache=cache)
        warnings = cls.synchronize_deliveries(api, cache=cache)
        # After the deliveries: Jasmin only lets a delivery day end once its
        # station days have ended.
        cls.end_unused_shares_delivery_days(
            api, changes_monday=changes_monday, cache=cache
        )
        return warnings

    @staticmethod
    def get_first_changeable_monday(week_monday: datetime.date) -> datetime.date:
        """Jasmin refuses validity periods that start in the past: changes to a week
        that already began only apply from the next week on. Jasmin compares with
        its own notion of today, so this does too."""
        today = timezone.now().date()
        first_monday_not_in_the_past = get_monday(today)
        if first_monday_not_in_the_past < today:
            first_monday_not_in_the_past += datetime.timedelta(days=7)
        return max(week_monday, first_monday_not_in_the_past)

    @staticmethod
    def get_earliest_movable_monday() -> datetime.date:
        """Jasmin refuses to create delivery days and station days starting in the
        past, but lets an existing one's start move back to the monday of the
        current week. Jasmin compares with its own notion of today, so this does
        too."""
        return get_monday(timezone.localdate())

    @classmethod
    def move_start_back(
        cls,
        api: JasminApiClient,
        viewset_class,
        object_id: str,
        week_monday: datetime.date,
        other_fields: dict | None = None,
    ) -> str | None:
        """Makes the delivery day or station day start with the given week, if
        Jasmin allows it. Returns the object's ID if it does, None otherwise."""
        if week_monday < cls.get_earliest_movable_monday():
            return None
        api.update(
            viewset_class,
            object_id,
            {"valid_from": week_monday, **(other_fields or {})},
        )
        return object_id

    @classmethod
    def synchronise_pickup_locations(cls, api: JasminApiClient):
        # Stations are deactivated instead of deleted: the station days and demand
        # of past weeks still reference them. Their station days get closed in
        # synchronise_delivery_station_days.
        tapir_names = set(PickupLocation.objects.values_list("name", flat=True))
        jasmin_stations_by_name = {
            station.short_name: station
            for station in DeliveryStation.objects.order_by("is_active")
        }

        for name in tapir_names:
            station = jasmin_stations_by_name.get(name)
            if station is None:
                api.create(DeliveryStationViewSet, {"short_name": name})
            elif not station.is_active:
                api.update(DeliveryStationViewSet, station.id, {"is_active": True})

        for name, station in jasmin_stations_by_name.items():
            if name not in tapir_names and station.is_active:
                api.update(DeliveryStationViewSet, station.id, {"is_active": False})

    @classmethod
    def synchronise_time_bound_objects(
        cls,
        api: JasminApiClient,
        viewset_class,
        tapir_keys: set,
        jasmin_objects_by_key: dict,
        changes_monday: datetime.date,
    ) -> set:
        """Reopens the Jasmin objects whose key is back in Tapir, ends the validity
        of the ones whose key isn't in Tapir anymore.

        Returns the keys for which a Jasmin object must be created."""
        keys_to_create = set()
        for key in tapir_keys:
            jasmin_object = jasmin_objects_by_key.get(key)
            if jasmin_object is None:
                keys_to_create.add(key)
            elif jasmin_object.valid_until is not None:
                # Reopening instead of creating a new object: Jasmin refuses
                # overlapping validity periods for the same share type or size.
                api.update(viewset_class, jasmin_object.id, {"valid_until": None})

        for key, jasmin_object in jasmin_objects_by_key.items():
            if key not in tapir_keys and jasmin_object.valid_until is None:
                cls.end_validity(api, viewset_class, jasmin_object, changes_monday)

        return keys_to_create

    @classmethod
    def end_validity(
        cls,
        api: JasminApiClient,
        viewset_class,
        time_bound_object,
        changes_monday: datetime.date,
    ):
        """Makes the object valid until the sunday before the given week.

        Validity periods can't end before they start: an object that starts on or
        after the given week gets deleted, or if Jasmin refuses the deletion
        (because demand rows reference it for example), stays valid until the end of
        its first week."""
        if time_bound_object.valid_from < changes_monday:
            api.update(
                viewset_class,
                time_bound_object.id,
                {"valid_until": changes_monday - datetime.timedelta(days=1)},
            )
            return

        try:
            api.destroy(viewset_class, time_bound_object.id)
        except JasminSynchronisationException:
            api.update(
                viewset_class,
                time_bound_object.id,
                {
                    "valid_until": time_bound_object.valid_from
                    + datetime.timedelta(days=6)
                },
            )

    @classmethod
    def synchronise_product_types(
        cls, api: JasminApiClient, changes_monday: datetime.date
    ):
        tapir_product_types_by_name = {
            product_type.name: product_type
            for product_type in ProductType.objects.exclude(
                delivery_cycle=NO_DELIVERY[0]
            )
        }
        # Ordered by validity so that the most recent object wins for each name
        jasmin_product_types_by_name = {
            product_type.name: product_type
            for product_type in ShareType.objects.order_by("valid_from")
        }

        names_to_create = cls.synchronise_time_bound_objects(
            api=api,
            viewset_class=ShareTypeViewSet,
            tapir_keys=set(tapir_product_types_by_name.keys()),
            jasmin_objects_by_key=jasmin_product_types_by_name,
            changes_monday=changes_monday,
        )
        for name in sorted(names_to_create):
            api.create(
                ShareTypeViewSet,
                cls.build_jasmin_product_type_data(tapir_product_types_by_name[name]),
            )

    @classmethod
    def build_jasmin_product_type_data(cls, tapir_product_type: ProductType) -> dict:
        # No share_option: the office picks it in Jasmin, syncs must not overwrite it.
        return {
            "name": tapir_product_type.name,
            "short_name": tapir_product_type.name,
            "delivery_cycle": cls.get_jasmin_delivery_cycle(
                tapir_product_type.delivery_cycle
            ),
            "valid_from": get_monday(tapir_product_type.created_at.date()),
        }

    @classmethod
    def get_jasmin_delivery_cycle(cls, tapir_delivery_cycle: str):
        if tapir_delivery_cycle not in cls.TAPIR_TO_JASMIN_DELIVERY_CYCLE_MAP:
            raise JasminSynchronisationException(
                f"Folgende Lieferzyklus wird von Jasmin nicht unterstützt: {tapir_delivery_cycle}"
            )

        return cls.TAPIR_TO_JASMIN_DELIVERY_CYCLE_MAP[tapir_delivery_cycle]

    @classmethod
    def synchronise_products(cls, api: JasminApiClient, changes_monday: datetime.date):
        # Product names are only unique within a product type ("M" can exist in
        # several types), so products are identified by their type's name and their
        # own name. In Jasmin: the share type's name and the variation's description.
        tapir_product_by_key = {
            (product.type.name, product.name): product
            for product in Product.objects.select_related("type").exclude(
                type__delivery_cycle=NO_DELIVERY[0]
            )
        }
        # Ordered by validity so that the most recent object wins for each key
        jasmin_product_by_key = {
            (product.share_type.name, product.description): product
            for product in ShareTypeVariation.objects.select_related(
                "share_type"
            ).order_by("valid_from")
        }

        keys_to_create = cls.synchronise_time_bound_objects(
            api=api,
            viewset_class=ShareTypeVariationViewSet,
            tapir_keys=set(tapir_product_by_key.keys()),
            jasmin_objects_by_key=jasmin_product_by_key,
            changes_monday=changes_monday,
        )
        for key in sorted(keys_to_create):
            api.create(
                ShareTypeVariationViewSet,
                cls.build_jasmin_product_data(tapir_product_by_key[key]),
            )

    @staticmethod
    def get_variation_code(product_type_name: str, product_name: str) -> str:
        """How the deliveries CSV references a product, see synchronise_products."""
        return f"{product_type_name} / {product_name}"

    @classmethod
    def build_jasmin_product_data(cls, tapir_product: Product) -> dict:
        return {
            "share_type": ShareType.objects.filter(name=tapir_product.type.name)
            .latest("valid_from")
            .id,
            "variation_type": ShareTypeVariation.VariationType.PHYSICAL,
            "size": cls.get_jasmin_size(tapir_product.name),
            "valid_from": get_monday(tapir_product.created_at.date()),
            "description": tapir_product.name,
        }

    @classmethod
    def get_jasmin_size(cls, product_name: str):
        for size in ShareTypeVariationSizeOptions:
            if size.value.casefold() == product_name.casefold():
                return size

        for keyword, size in cls.KEYWORD_TO_JASMIN_SIZE_MAP.items():
            if keyword.casefold() in product_name.casefold():
                return size

        sizes_in_name = {
            cls.SIZE_TOKEN_TO_JASMIN_SIZE[token]
            for token in re.split(r"[\W_]+", product_name)
            if token in cls.SIZE_TOKEN_TO_JASMIN_SIZE
        }
        if len(sizes_in_name) == 1:
            return sizes_in_name.pop()

        raise JasminSynchronisationException(
            f"Folgende Produktgröße wird von Jasmin nicht unterstützt: {product_name}"
        )

    @classmethod
    def synchronise_product_prices(cls, api: JasminApiClient, cache: dict):
        jasmin_product_by_key = {
            (product.share_type.name, product.description): product
            for product in ShareTypeVariation.objects.select_related(
                "share_type"
            ).order_by("valid_from")
        }
        for tapir_product in Product.objects.select_related("type").exclude(
            type__delivery_cycle=NO_DELIVERY[0]
        ):
            jasmin_product = jasmin_product_by_key[
                (tapir_product.type.name, tapir_product.name)
            ]
            cls.synchronise_variation_prices(
                api=api,
                jasmin_product=jasmin_product,
                price_windows=cls.build_price_windows(
                    tapir_product=tapir_product,
                    jasmin_product=jasmin_product,
                    cache=cache,
                ),
            )

    @classmethod
    def build_price_windows(
        cls,
        tapir_product: Product,
        jasmin_product: ShareTypeVariation,
        cache: dict,
    ) -> list[dict]:
        """The product's gross prices per delivery in Jasmin's whole-week validity
        periods, from the start of the Jasmin product on. A price or tax rate
        that changes during a week applies to the whole week."""
        change_dates = {jasmin_product.valid_from}
        change_dates.update(
            price.valid_from
            for price in TapirCache.get_product_prices_by_product_id(
                cache=cache, product_id=tapir_product.id
            )
        )
        change_dates.update(
            tax_rate.valid_from
            for tax_rate in TapirCache.get_product_type_tax_rates(
                product_type=tapir_product.type, cache=cache
            )
        )

        values_by_monday = {}
        for change_date in sorted(change_dates):
            if change_date < jasmin_product.valid_from:
                continue
            monday = get_monday(change_date)
            if (
                jasmin_product.valid_until is not None
                and monday > jasmin_product.valid_until
            ):
                continue
            values = cls.build_price_values(
                tapir_product=tapir_product, at_date=change_date, cache=cache
            )
            if values is not None:
                values_by_monday[monday] = values

        windows = []
        for monday, values in sorted(values_by_monday.items()):
            if windows and windows[-1]["values"] == values:
                continue
            windows.append({"valid_from": monday, "values": values})

        return [
            {
                "valid_from": window["valid_from"],
                "valid_until": (
                    windows[index + 1]["valid_from"] - datetime.timedelta(days=1)
                    if index + 1 < len(windows)
                    else None
                ),
                **window["values"],
            }
            for index, window in enumerate(windows)
        ]

    @classmethod
    def build_price_values(
        cls, tapir_product: Product, at_date: datetime.date, cache: dict
    ) -> dict | None:
        product_price = get_product_price(
            product=tapir_product, reference_date=at_date, cache=cache
        )
        if product_price is None:
            return None

        price_per_delivery = (
            DeliveryPriceCalculator.get_price_of_single_delivery_from_monthly_price(
                monthly_price=product_price.price,
                delivery_cycle=tapir_product.type.delivery_cycle,
                at_date=at_date,
            )
        )
        tax_rate = TaxRateService.get_tax_rate(
            product_type=tapir_product.type, at_date=at_date, cache=cache
        )
        return {
            "price_per_delivery": round(price_per_delivery, 2),
            # Tapir stores 0.07 for 7 %, Jasmin 7.00
            "tax_rate": round(Decimal(str(tax_rate)) * 100, 2),
        }

    @classmethod
    def synchronise_variation_prices(
        cls,
        api: JasminApiClient,
        jasmin_product: ShareTypeVariation,
        price_windows: list[dict],
    ):
        """Existing prices are updated rather than replaced where possible, so that
        what the office entered on them in Jasmin stays.

        Jasmin refuses overlapping prices and a new price that starts before the
        open one, so only the existing prices that start like the first windows
        are kept: the others get deleted before the missing windows are created
        in order."""
        jasmin_prices = list(
            ShareTypeVariationGrossPrice.objects.filter(
                share_type_variation=jasmin_product
            ).order_by("valid_from")
        )
        number_of_kept_prices = 0
        while (
            number_of_kept_prices < min(len(jasmin_prices), len(price_windows))
            and jasmin_prices[number_of_kept_prices].valid_from
            == price_windows[number_of_kept_prices]["valid_from"]
        ):
            number_of_kept_prices += 1

        for jasmin_price in jasmin_prices[number_of_kept_prices:]:
            api.destroy(ShareTypeVariationGrossPriceViewSet, jasmin_price.id)

        for jasmin_price, window in zip(
            jasmin_prices[:number_of_kept_prices],
            price_windows[:number_of_kept_prices],
        ):
            changed_fields = {
                field: value
                for field, value in window.items()
                if getattr(jasmin_price, field) != value
            }
            if changed_fields:
                api.update(
                    ShareTypeVariationGrossPriceViewSet, jasmin_price.id, changed_fields
                )

        for window in price_windows[number_of_kept_prices:]:
            api.create(
                ShareTypeVariationGrossPriceViewSet,
                {"share_type_variation": jasmin_product.id, **window},
            )

    @classmethod
    def synchronise_tenant(cls, api: JasminApiClient, cache: dict):
        zip_code, city = cls.split_zip_code_and_city(
            get_parameter_value(key=ParameterKeys.SITE_CITY, cache=cache)
        )
        tapir_data = {
            "name": get_parameter_value(key=ParameterKeys.SITE_NAME, cache=cache),
            "address": get_parameter_value(key=ParameterKeys.SITE_STREET, cache=cache),
            "zip_code": zip_code,
            "city": city,
            "email": get_parameter_value(key=ParameterKeys.SITE_EMAIL, cache=cache),
            "phone_number": get_parameter_value(
                key=ParameterKeys.SITE_ADMIN_TELEPHONE, cache=cache
            ),
            "website": get_parameter_value(
                key=ParameterKeys.SITE_WEBSITE_LINK, cache=cache
            ),
        }
        # The connection keeps the tenant it loaded first, possibly outdated
        tenant = Tenant.objects.get(pk=connection.tenant.pk)
        changed_fields = {
            field: value
            for field, value in tapir_data.items()
            if getattr(tenant, field) != value
        }
        if changed_fields:
            api.update(TenantViewSet, tenant.pk, changed_fields)

    @staticmethod
    def split_zip_code_and_city(zip_code_and_city: str) -> tuple[str, str]:
        match = re.fullmatch(r"(\d+)\s+(.+)", zip_code_and_city.strip())
        if match is None:
            return "", zip_code_and_city.strip()
        return match.group(1), match.group(2)

    @classmethod
    def synchronize_deliveries(cls, api: JasminApiClient, cache: dict) -> list[str]:
        warnings = []
        delivery_date = get_next_delivery_date(cache=cache)
        for _ in range(cls.NUMBER_OF_DELIVERIES_TO_SYNCHRONISE):
            warnings.extend(
                cls.synchronize_delivery(api, delivery_date=delivery_date, cache=cache)
            )
            delivery_date = get_next_delivery_date(
                reference_date=delivery_date + datetime.timedelta(days=1),
                cache=cache,
            )

        return warnings

    @classmethod
    def synchronize_delivery(
        cls, api: JasminApiClient, delivery_date: datetime.date, cache: dict
    ) -> list[str]:
        year, delivery_week, _ = delivery_date.isocalendar()
        week_monday = get_monday(delivery_date)

        cls.synchronise_delivery_station_days(
            api, delivery_date=delivery_date, cache=cache
        )
        cls.synchronise_code_mappings(api, week_monday)
        rows, warnings = cls.build_delivery_rows(
            delivery_date=delivery_date, cache=cache
        )

        original_filename = f"tapir_deliveries_{year}_KW{delivery_week}.csv"
        try:
            batch = ShareImportService.ingest_upload(
                file_bytes=cls.build_deliveries_csv(rows),
                original_filename=original_filename,
                year=year,
                delivery_week=delivery_week,
                uploaded_by=api.user,
            )
        except ShareImportFileAlreadyUsed as error:
            if error.details["status"] == ShareImportBatch.STATUS_APPLIED:
                # The demand currently applied for that week is already up-to-date.
                return warnings

            # The same file was applied before but has been superseded by another one
            # since then (for example a joker that got taken then cancelled).
            # Jasmin refuses the same file twice, the note makes the file unique.
            batch = ShareImportService.ingest_upload(
                file_bytes=cls.build_deliveries_csv(
                    rows, note=f"Tapir-Sync {get_now(cache=cache).isoformat()}"
                ),
                original_filename=original_filename,
                year=year,
                delivery_week=delivery_week,
                uploaded_by=api.user,
            )

        cls.apply_batch(batch, user=api.user)
        return warnings

    @classmethod
    def apply_batch(cls, batch: ShareImportBatch, user) -> ShareImportBatch:
        outcome = ShareImportService.parse_and_validate(batch)
        if not outcome.is_ok:
            raise JasminSynchronisationException(
                f"Die Lieferungen für KW{batch.delivery_week} {batch.year} konnten "
                f"nicht importiert werden: {outcome.errors}"
            )

        ShareImportService.build_preview(batch, outcome.rows)
        return ShareImportService.apply(batch, outcome.rows, applied_by=user)

    @classmethod
    def synchronise_delivery_station_days(
        cls, api: JasminApiClient, delivery_date: datetime.date, cache: dict
    ):
        # Station days are valid for whole ISO weeks, starting on a monday.
        week_monday = get_monday(delivery_date)
        changes_monday = cls.get_first_changeable_monday(week_monday)

        station_id_by_name = dict(
            DeliveryStation.objects.filter(is_active=True).values_list(
                "short_name", "id"
            )
        )
        tour_and_stop_order_by_pickup_location_id = (
            cls.get_tour_and_stop_order_by_pickup_location_id()
        )
        first_opening_time_by_pickup_location_and_day = {}
        for opening_time in PickupLocationOpeningTime.objects.order_by(
            "open_time", "close_time", "id"
        ):
            first_opening_time_by_pickup_location_and_day.setdefault(
                (opening_time.pickup_location_id, opening_time.day_of_week),
                opening_time,
            )
        shares_delivery_day_id_by_day_number = {}
        shares_delivery_day_valid_until_by_day_number = {}
        wanted_fields_by_station_and_day_id = {}
        for pickup_location in PickupLocation.objects.all():
            day_number = PickupLocationDeliveryDayService.get_delivery_day(
                pickup_location_id=pickup_location.id, cache=cache
            )
            if day_number is None:
                continue

            if day_number not in shares_delivery_day_id_by_day_number:
                shares_delivery_day_id = cls.get_or_create_shares_delivery_day_id(
                    api, day_number=day_number, week_monday=week_monday
                )
                shares_delivery_day_id_by_day_number[day_number] = (
                    shares_delivery_day_id
                )
                # Only set if the delivery day got restarted in Jasmin, see
                # get_or_create_shares_delivery_day_id
                shares_delivery_day_valid_until_by_day_number[day_number] = (
                    SharesDeliveryDay.objects.filter(id=shares_delivery_day_id)
                    .values_list("valid_until", flat=True)
                    .first()
                )
            shares_delivery_day_id = shares_delivery_day_id_by_day_number[day_number]
            opening_time = first_opening_time_by_pickup_location_and_day.get(
                (pickup_location.id, day_number)
            )
            tour_number, stop_order = tour_and_stop_order_by_pickup_location_id[
                pickup_location.id
            ]
            wanted_fields_by_station_and_day_id[
                (station_id_by_name[pickup_location.name], shares_delivery_day_id)
            ] = {
                "pickup_time_begin": opening_time.open_time if opening_time else None,
                "pickup_time_end": opening_time.close_time if opening_time else None,
                "tour_number": tour_number,
                "stop_order": stop_order,
                # Reopens a station day that got closed while it was referenced, as
                # far as its delivery day allows: Jasmin refuses station days
                # outliving it.
                "valid_until": shares_delivery_day_valid_until_by_day_number[
                    day_number
                ],
            }

        existing_station_days_by_station_and_day_id = {
            (station_day.delivery_station_id, station_day.delivery_day_id): station_day
            for station_day in DeliveryStationDay.objects.filter(
                active_on_date_q(week_monday)
            )
        }

        for key, station_day in existing_station_days_by_station_and_day_id.items():
            if (
                key in wanted_fields_by_station_and_day_id
                or station_day.valid_until is not None
            ):
                continue
            cls.end_station_day_validity(api, station_day, week_monday, changes_monday)

        for (
            station_id,
            day_id,
        ), wanted_fields in wanted_fields_by_station_and_day_id.items():
            station_day = existing_station_days_by_station_and_day_id.get(
                (station_id, day_id)
            )
            if station_day is None:
                if day_id is None:
                    # The delivery day itself only starts after this week
                    continue
                if (
                    wanted_fields["valid_until"] is not None
                    and wanted_fields["valid_until"] < changes_monday
                ):
                    # The delivery day ends before the first week Jasmin allows
                    # creating a station day for.
                    continue
                later_station_day = cls.get_station_day_starting_later(
                    station_id, day_id, week_monday
                )
                if later_station_day is not None:
                    # Created while synchronising another week, starting with the
                    # first week Jasmin allowed to create it for.
                    station_day_id = later_station_day.id
                else:
                    station_day_id = api.create(
                        DeliveryStationDayViewSet,
                        {
                            "delivery_station": station_id,
                            "delivery_day": day_id,
                            "valid_from": changes_monday,
                            **wanted_fields,
                        },
                    )["id"]
                    if changes_monday == week_monday:
                        continue
                cls.move_start_back(
                    api,
                    DeliveryStationDayViewSet,
                    station_day_id,
                    week_monday,
                    other_fields=wanted_fields,
                )
                continue

            if all(
                getattr(station_day, field) == value
                for field, value in wanted_fields.items()
            ):
                continue
            api.update(DeliveryStationDayViewSet, station_day.id, wanted_fields)

    @classmethod
    def end_station_day_validity(
        cls,
        api: JasminApiClient,
        station_day: DeliveryStationDay,
        week_monday: datetime.date,
        changes_monday: datetime.date,
    ):
        """Makes the station day end before the given week if Jasmin allows it, so
        that it doesn't overlap with the station day replacing it, which starts with
        that week (see move_start_back). Otherwise, like for other objects, before
        the first week Jasmin still allows changes for."""
        if week_monday < changes_monday:
            try:
                cls.end_validity(
                    api, DeliveryStationDayViewSet, station_day, week_monday
                )
                return
            except JasminSynchronisationException:
                pass
        cls.end_validity(api, DeliveryStationDayViewSet, station_day, changes_monday)

    @staticmethod
    def get_station_day_starting_later(
        station_id: str, day_id: str, week_monday: datetime.date
    ) -> DeliveryStationDay | None:
        return (
            DeliveryStationDay.objects.filter(
                delivery_station_id=station_id,
                delivery_day_id=day_id,
                valid_from__gt=week_monday,
            )
            .order_by("valid_from")
            .first()
        )

    @classmethod
    def end_unused_shares_delivery_days(
        cls, api: JasminApiClient, changes_monday: datetime.date, cache: dict
    ):
        used_day_numbers = {
            PickupLocationDeliveryDayService.get_delivery_day(
                pickup_location_id=pickup_location_id, cache=cache
            )
            for pickup_location_id in PickupLocation.objects.values_list(
                "id", flat=True
            )
        }
        for shares_delivery_day in SharesDeliveryDay.objects.filter(
            valid_until__isnull=True
        ).exclude(day_number__in=used_day_numbers - {None}):
            end_monday = cls.get_first_monday_without_references(
                shares_delivery_day, changes_monday=changes_monday
            )
            if end_monday is None:
                continue
            cls.end_validity(
                api, SharesDeliveryDayViewSet, shares_delivery_day, end_monday
            )

    @staticmethod
    def get_first_monday_without_references(
        shares_delivery_day: SharesDeliveryDay, changes_monday: datetime.date
    ) -> datetime.date | None:
        """Jasmin refuses to end a delivery day before the end of its station days
        and shares. Returns None if one of its station days is still open."""
        station_days = DeliveryStationDay.objects.filter(
            delivery_day=shares_delivery_day
        )
        if station_days.filter(valid_until__isnull=True).exists():
            return None

        end_monday = changes_monday
        last_station_day = station_days.order_by("-valid_until").first()
        if last_station_day is not None:
            end_monday = max(
                end_monday, last_station_day.valid_until + datetime.timedelta(days=1)
            )
        last_share = (
            Share.objects.filter(delivery_day=shares_delivery_day)
            .order_by("-year", "-delivery_week")
            .first()
        )
        if last_share is not None:
            end_monday = max(
                end_monday,
                datetime.date.fromisocalendar(
                    last_share.year, last_share.delivery_week, 1
                )
                + datetime.timedelta(days=7),
            )
        return end_monday

    @classmethod
    def get_tour_and_stop_order_by_pickup_location_id(cls) -> dict:
        # Tapir doesn't store an order: like the location route exports, routes and
        # the pickup locations within them are sorted by name. Pickup locations
        # without a route are grouped in an extra tour after the last route.
        routes = list(LocationRoute.objects.order_by("name"))
        tour_number_by_route_id = {
            route.id: tour_number for tour_number, route in enumerate(routes, start=1)
        }
        tour_number_without_route = len(routes) + 1

        tour_and_stop_order_by_pickup_location_id = {}
        next_stop_order_by_tour_number = {}
        for pickup_location in PickupLocation.objects.order_by("name"):
            tour_number = tour_number_by_route_id.get(
                pickup_location.location_route_id, tour_number_without_route
            )
            stop_order = next_stop_order_by_tour_number.get(tour_number, 1)
            next_stop_order_by_tour_number[tour_number] = stop_order + 1
            tour_and_stop_order_by_pickup_location_id[pickup_location.id] = (
                tour_number,
                stop_order,
            )

        return tour_and_stop_order_by_pickup_location_id

    @classmethod
    def get_or_create_shares_delivery_day_id(
        cls, api: JasminApiClient, day_number: int, week_monday: datetime.date
    ) -> str | None:
        """The delivery day valid in the given week, created if there is none.

        Returns None if the delivery day can only start after the given week: Jasmin
        refuses to create one starting in the past, and to move an existing one's
        start back before the current week."""
        shares_delivery_day = SharesDeliveryDay.objects.filter(
            active_on_date_q(week_monday), day_number=day_number
        ).first()
        if shares_delivery_day is not None:
            if shares_delivery_day.valid_until is not None and not cls.has_successor(
                shares_delivery_day
            ):
                # Ended while no pickup location used it. Reopening instead of
                # creating a new one: Jasmin refuses overlapping validity periods.
                # One with a successor got restarted in Jasmin and stays as is.
                api.update(
                    SharesDeliveryDayViewSet,
                    shares_delivery_day.id,
                    {"valid_until": None},
                )
            return shares_delivery_day.id

        later_shares_delivery_day = (
            SharesDeliveryDay.objects.filter(
                day_number=day_number, valid_from__gt=week_monday
            )
            .order_by("valid_from")
            .first()
        )
        if later_shares_delivery_day is not None:
            # Created while synchronising another week, starting with the first
            # week Jasmin allowed to create it for.
            return cls.move_start_back(
                api, SharesDeliveryDayViewSet, later_shares_delivery_day.id, week_monday
            )

        valid_from = cls.get_first_changeable_monday(week_monday)
        shares_delivery_day_id = api.create(
            SharesDeliveryDayViewSet,
            {"day_number": day_number, "valid_from": valid_from},
        )["id"]
        if valid_from == week_monday:
            return shares_delivery_day_id
        return cls.move_start_back(
            api, SharesDeliveryDayViewSet, shares_delivery_day_id, week_monday
        )

    @staticmethod
    def has_successor(shares_delivery_day: SharesDeliveryDay) -> bool:
        return SharesDeliveryDay.objects.filter(
            day_number=shares_delivery_day.day_number,
            valid_from__gt=shares_delivery_day.valid_until,
        ).exists()

    @classmethod
    def build_deliveries_csv(cls, rows: list[dict], note: str | None = None) -> bytes:
        output = io.StringIO()
        writer = csv.DictWriter(
            output,
            fieldnames=[
                "year",
                "delivery_week",
                "delivery_station_code",
                "delivery_day_code",
                "variation_code",
                "quantity",
                *(["note"] if note is not None else []),
            ],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, **({"note": note} if note is not None else {})})

        return output.getvalue().encode("utf-8")

    @classmethod
    def build_delivery_rows(
        cls, delivery_date: datetime.date, cache: dict
    ) -> tuple[list[dict], list[str]]:
        """The rows of the deliveries CSV, and warnings about the deliveries left out
        because their station day or product doesn't exist in Jasmin in that week."""
        year, delivery_week, _ = delivery_date.isocalendar()
        week_monday = get_monday(delivery_date)
        pickup_location_id_by_name = dict(
            PickupLocation.objects.values_list("name", "id")
        )
        jasmin_station_days = set(
            DeliveryStationDay.objects.filter(
                active_on_date_q(week_monday), delivery_station__is_active=True
            ).values_list("delivery_station__short_name", "delivery_day__day_number")
        )
        jasmin_variation_codes = {
            cls.get_variation_code(share_type_name, description)
            for share_type_name, description in ShareTypeVariation.objects.filter(
                active_on_date_q(week_monday)
            ).values_list("share_type__name", "description")
        }

        rows = []
        left_out_quantity_by_pickup_location_name = {}
        for product_type in ProductType.objects.exclude(
            delivery_cycle=NO_DELIVERY[0]
        ).order_by("name"):
            subscriptions_by_pickup_location_name = (
                PickListBuilder.get_subscriptions_grouped_by_pickup_location_name(
                    delivery_date=delivery_date,
                    cache=cache,
                    product_type=product_type,
                )
            )
            for pickup_location_name in sorted(
                subscriptions_by_pickup_location_name.keys()
            ):
                subscriptions = PickListBuilder.get_delivered_subscriptions(
                    subscriptions=subscriptions_by_pickup_location_name[
                        pickup_location_name
                    ],
                    delivery_date=delivery_date,
                    cache=cache,
                )
                if len(subscriptions) == 0:
                    continue

                delivery_day = PickupLocationDeliveryDayService.get_delivery_day(
                    pickup_location_id=pickup_location_id_by_name[pickup_location_name],
                    cache=cache,
                )
                if delivery_day is None:
                    raise JasminSynchronisationException(
                        f"Folgender Verteilort hat keine Öffnungszeiten, "
                        f"der Liefertag kann nicht bestimmt werden: {pickup_location_name}"
                    )

                quantities_by_product_name = (
                    PickListBuilder.get_delivery_quantity_by_product_name(subscriptions)
                )
                for product_name, quantity in sorted(
                    quantities_by_product_name.items()
                ):
                    variation_code = cls.get_variation_code(
                        product_type.name, product_name
                    )
                    if (
                        pickup_location_name,
                        delivery_day,
                    ) not in jasmin_station_days or (
                        variation_code not in jasmin_variation_codes
                    ):
                        left_out_quantity_by_pickup_location_name[
                            pickup_location_name
                        ] = (
                            left_out_quantity_by_pickup_location_name.get(
                                pickup_location_name, 0
                            )
                            + quantity
                        )
                        continue

                    rows.append(
                        {
                            "year": year,
                            "delivery_week": delivery_week,
                            "delivery_station_code": pickup_location_name,
                            "delivery_day_code": delivery_day,
                            "variation_code": variation_code,
                            "quantity": quantity,
                        }
                    )

        warnings = [
            f"KW{delivery_week} {year}: {quantity} Anteil(e) für {pickup_location_name} "
            f"nicht übertragen, der Verteilort oder das Produkt existiert in Jasmin "
            f"erst ab einer späteren Woche."
            for pickup_location_name, quantity in sorted(
                left_out_quantity_by_pickup_location_name.items()
            )
        ]
        return rows, warnings

    @classmethod
    def synchronise_code_mappings(
        cls, api: JasminApiClient, reference_date: datetime.date
    ):
        # The deliveries CSV references stations by name, variations by product type
        # and product name (see get_variation_code) and days by day number (0=Monday
        # in both Tapir and Jasmin).
        internal_id_by_code_by_kind = {
            ExternalCodeMapping.KIND_STATION: {
                short_name: str(station_id)
                for station_id, short_name in DeliveryStation.objects.filter(
                    is_active=True
                ).values_list("id", "short_name")
            },
            ExternalCodeMapping.KIND_VARIATION: {
                cls.get_variation_code(share_type_name, description): str(variation_id)
                for variation_id, share_type_name, description in (
                    ShareTypeVariation.objects.filter(
                        active_on_date_q(reference_date)
                    ).values_list("id", "share_type__name", "description")
                )
            },
            ExternalCodeMapping.KIND_DAY: {
                str(day_number): str(day_id)
                for day_id, day_number in SharesDeliveryDay.objects.filter(
                    active_on_date_q(reference_date)
                ).values_list("id", "day_number")
            },
        }

        existing_mappings = {
            (mapping.kind, mapping.external_code): mapping
            for mapping in ExternalCodeMapping.objects.all()
        }
        for kind, internal_id_by_code in internal_id_by_code_by_kind.items():
            for code, internal_id in internal_id_by_code.items():
                mapping = existing_mappings.get((kind, code))
                if mapping is None:
                    api.create(
                        ExternalCodeMappingViewSet,
                        {
                            "kind": kind,
                            "external_code": code,
                            "internal_id": internal_id,
                        },
                    )
                elif mapping.internal_id != internal_id:
                    api.update(
                        ExternalCodeMappingViewSet,
                        mapping.id,
                        {"internal_id": internal_id},
                    )
