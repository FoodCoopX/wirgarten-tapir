import datetime
from decimal import Decimal

from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.pickup_locations.models import (
    PickupLocationBasketCapacity,
    PickupLocationDeliveryCharge,
)
from tapir.utils.config import Organization
from tapir.utils.services.test_data_generation.product_generator import (
    BREAD_PRODUCT_TYPE_NAME,
)
from tapir.utils.services.test_data_generation.survey_profile import SurveyProfile
from tapir.utils.services.test_data_generation.vierlande_generator import (
    VierlandeGenerator,
)
from tapir.wirgarten.models import (
    PickupLocation,
    PickupLocationCapability,
    PickupLocationOpeningTime,
    ProductType,
)
from tapir.wirgarten.tests.factories import (
    PickupLocationFactory,
    PickupLocationCapabilityFactory,
    LocationRouteFactory,
)


class PickupLocationGenerator:
    @classmethod
    def generate_pickup_locations(cls, organization: Organization):
        profile = SurveyProfile.get(organization)
        organization = (
            profile.base_organization if profile is not None else organization
        )
        match organization:
            case Organization.WIRGARTEN:
                cls.generate_pickup_locations_for_wirgarten()
            case Organization.BIOTOP:
                cls.generate_pickup_locations_for_biotop()
            case Organization.VEREIN:
                cls.generate_pickup_locations_for_wirgarten()
            case Organization.VIERLANDE:
                VierlandeGenerator.generate_pickup_locations()
            case Organization.L2G:
                cls.generate_pickup_locations_for_l2g()
            case Organization.MM:
                cls.generate_pickup_locations_for_mm()
            case Organization.BAKERY:
                cls.generate_pickup_locations_for_bakery()
            case _:
                raise TapirImproperlyConfigured(f"Unknown organization: {organization}")

        cls.generate_home_delivery_location()

    @classmethod
    def generate_home_delivery_location(cls):
        depot = PickupLocation.objects.order_by("created_at").first()
        home_delivery = PickupLocationFactory.create(
            name="Hauslieferung",
            is_home_delivery=True,
            latitude=None,
            longitude=None,
            street=depot.street,
            postcode=depot.postcode,
            city=depot.city,
            info="Lieferung an die eigene Haustür.",
        )

        for capability in PickupLocationCapability.objects.filter(
            pickup_location=depot
        ):
            PickupLocationCapabilityFactory.create(
                pickup_location=home_delivery,
                product_type=capability.product_type,
                max_capacity=20,
            )
        for basket_capacity in PickupLocationBasketCapacity.objects.filter(
            pickup_location=depot
        ):
            PickupLocationBasketCapacity.objects.create(
                pickup_location=home_delivery,
                basket_size_name=basket_capacity.basket_size_name,
                capacity=20,
            )

        delivery_day = (
            PickupLocationOpeningTime.objects.filter(pickup_location=depot)
            .order_by("day_of_week")
            .first()
            .day_of_week
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=home_delivery,
            day_of_week=delivery_day,
            open_time=datetime.time(hour=14),
            close_time=datetime.time(hour=19),
        )

        PickupLocationDeliveryCharge.objects.create(
            pickup_location=home_delivery,
            amount=Decimal("3.50"),
            valid_from=datetime.date(year=2020, month=1, day=6),
        )

    @classmethod
    def generate_pickup_locations_for_wirgarten(cls):
        ernteanteile = ProductType.objects.get(name="Ernteanteil")
        huehneranteile = ProductType.objects.get(name="Hühneranteil")

        wirgarten = PickupLocationFactory.create(
            name="WirGarten Lüneburg",
            latitude=53.2731785,
            longitude=10.3741809,
            street="Vögelser Straße 25",
            postcode="21339",
            city="Lüneburg-Ochtmissen",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=wirgarten, max_capacity=30, product_type=ernteanteile
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=wirgarten, max_capacity=None, product_type=huehneranteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=wirgarten,
            day_of_week=3,
            open_time=datetime.time(hour=8),
            close_time=datetime.time(hour=17),
        )

        edeka = PickupLocationFactory.create(
            name="Edeka Bergmann",
            latitude=53.2443079,
            longitude=10.3996325,
            street="Sülfmeisterstraße 3",
            postcode="21335",
            city="Lüneburg",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=edeka, max_capacity=60, product_type=ernteanteile
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=edeka, max_capacity=None, product_type=huehneranteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=edeka,
            day_of_week=3,
            open_time=datetime.time(hour=8),
            close_time=datetime.time(hour=20),
        )

        fluse = PickupLocationFactory.create(
            name="Wohnprojekt Fluse",
            latitude=53.2541747,
            longitude=10.4238272,
            street="Meisterweg 100",
            postcode="21337",
            city="Lüneburg",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=fluse, max_capacity=60, product_type=ernteanteile
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=fluse, max_capacity=0, product_type=huehneranteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=fluse,
            day_of_week=3,
            open_time=datetime.time(hour=1),
            close_time=datetime.time(hour=18, minute=30),
        )

        frohnatur = PickupLocationFactory.create(
            name="FrohNatur",
            latitude=53.2476476,
            longitude=10.3533381,
            street="An der Eulenburg 28",
            postcode="21391",
            city="Reppenstedt",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=frohnatur, max_capacity=30, product_type=ernteanteile
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=frohnatur, max_capacity=0, product_type=huehneranteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=frohnatur,
            day_of_week=2,
            open_time=datetime.time(hour=13),
            close_time=datetime.time(hour=18),
        )

        garage = PickupLocationFactory.create(
            name="Garage am Finkenberg",
            latitude=53.2421706,
            longitude=10.3937467,
            street="Finkenberg 1",
            postcode="21339",
            city="Lüneburg",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=garage, max_capacity=None, product_type=ernteanteile
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=garage, max_capacity=None, product_type=huehneranteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=garage,
            day_of_week=2,
            open_time=datetime.time(hour=15, minute=30),
            close_time=datetime.time(hour=23, minute=59),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=garage,
            day_of_week=3,
            open_time=datetime.time(hour=13),
            close_time=datetime.time(hour=18),
        )

        gemeinde = PickupLocationFactory.create(
            name="Paul-Gerhardt-Gemeinde",
            latitude=53.2477177,
            longitude=10.4385238,
            street="Bunsenstr. 82",
            postcode="21337",
            city="Lüneburg",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=gemeinde, max_capacity=30, product_type=ernteanteile
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=gemeinde, max_capacity=None, product_type=huehneranteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=gemeinde,
            day_of_week=3,
            open_time=datetime.time(hour=10, minute=0),
            close_time=datetime.time(hour=19, minute=00),
        )

        uni = PickupLocationFactory.create(
            name="Uni-Campus",
            latitude=53.2477453,
            longitude=10.4231546,
            street="Scharnhorststr. 1",
            postcode="21335",
            city="Lüneburg",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=uni, max_capacity=60, product_type=ernteanteile
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=uni, max_capacity=None, product_type=huehneranteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=uni,
            day_of_week=2,
            open_time=datetime.time(hour=16, minute=0),
            close_time=datetime.time(hour=23, minute=59),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=uni,
            day_of_week=3,
            open_time=datetime.time(hour=0, minute=0),
            close_time=datetime.time(hour=12, minute=0),
        )

        feldstrasse = PickupLocationFactory.create(
            name="Feldstraße (Rotes Feld)",
            latitude=53.2424043,
            longitude=10.4074418,
            street="Feldstr. 14",
            postcode="21335",
            city="Lüneburg",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=feldstrasse, max_capacity=33, product_type=ernteanteile
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=feldstrasse, max_capacity=None, product_type=huehneranteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=feldstrasse,
            day_of_week=2,
            open_time=datetime.time(hour=13, minute=30),
            close_time=datetime.time(hour=20, minute=0),
        )

        lena = PickupLocationFactory.create(
            name="LeNa",
            latitude=53.2574314,
            longitude=10.3790822,
            street="Brockwinkler Weg 72b",
            postcode="21339",
            city="Lüneburg",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=lena, max_capacity=15, product_type=ernteanteile
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=lena, max_capacity=15, product_type=huehneranteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=lena,
            day_of_week=2,
            open_time=datetime.time(hour=17, minute=0),
            close_time=datetime.time(hour=21, minute=0),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=lena,
            day_of_week=3,
            open_time=datetime.time(hour=8, minute=0),
            close_time=datetime.time(hour=21, minute=0),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=lena,
            day_of_week=4,
            open_time=datetime.time(hour=8, minute=0),
            close_time=datetime.time(hour=21, minute=0),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=lena,
            day_of_week=5,
            open_time=datetime.time(hour=8, minute=0),
            close_time=datetime.time(hour=12, minute=0),
        )

    @classmethod
    def generate_pickup_locations_for_biotop(cls):
        toelzer_route = LocationRouteFactory.create(name="Tölz")
        biodelikat = PickupLocationFactory.create(
            name="Biodelikat",
            latitude=47.7603882,
            longitude=11.5542721,
            location_route=toelzer_route,
            route_info="kleine Kisten links, große Tauschkiste",
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=biodelikat,
            day_of_week=5,
            open_time=datetime.time(hour=7),
            close_time=datetime.time(hour=18),
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=biodelikat,
            capacity=10,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=biodelikat,
            capacity=10,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=biodelikat,
            day_of_week=4,
            open_time=datetime.time(hour=15),
            close_time=datetime.time(hour=19),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=biodelikat,
            day_of_week=5,
            open_time=datetime.time(hour=8),
            close_time=datetime.time(hour=15),
        )

        zentrum = PickupLocationFactory.create(
            name="Reginriedstraße",
            latitude=47.7574811,
            longitude=11.569017,
            location_route=toelzer_route,
            route_info="kleine Kisten rechts, kleine Tauschkiste",
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=zentrum,
            capacity=10,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=zentrum,
            capacity=15,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=zentrum,
            day_of_week=4,
            open_time=datetime.time(hour=15),
            close_time=datetime.time(hour=21),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=zentrum,
            day_of_week=5,
            open_time=datetime.time(hour=7),
            close_time=datetime.time(hour=18),
        )

        badeteil = PickupLocationFactory.create(
            name="Schützenweg",
            latitude=47.7565423,
            longitude=11.5483139,
            location_route=toelzer_route,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=badeteil,
            capacity=15,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=badeteil,
            capacity=20,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=badeteil,
            day_of_week=4,
            open_time=datetime.time(hour=15),
            close_time=datetime.time(hour=21),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=badeteil,
            day_of_week=5,
            open_time=datetime.time(hour=6),
            close_time=datetime.time(hour=18),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=badeteil,
            day_of_week=6,
            open_time=datetime.time(hour=6),
            close_time=datetime.time(hour=18),
        )

        norden = PickupLocationFactory.create(
            name="Ludwig-Thoma-Straße",
            latitude=47.7698548,
            longitude=11.5626015,
            location_route=toelzer_route,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=norden,
            capacity=10,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=norden,
            capacity=15,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=norden,
            day_of_week=4,
            open_time=datetime.time(hour=15),
            close_time=datetime.time(hour=21),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=norden,
            day_of_week=5,
            open_time=datetime.time(hour=7),
            close_time=datetime.time(hour=18),
        )

        lenggriesser_route = LocationRouteFactory.create(name="Lenggries")
        hofpunkt = PickupLocationFactory.create(
            name="Biotop-Hofpunkt",
            latitude=47.6946584,
            longitude=11.5700489,
            location_route=lenggriesser_route,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=hofpunkt,
            capacity=3,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=hofpunkt,
            capacity=11,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=hofpunkt,
            day_of_week=4,
            open_time=datetime.time(hour=10),
            close_time=datetime.time(hour=23, minute=59),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=hofpunkt,
            day_of_week=5,
            open_time=datetime.time(hour=0),
            close_time=datetime.time(hour=23, minute=59),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=hofpunkt,
            day_of_week=6,
            open_time=datetime.time(hour=0),
            close_time=datetime.time(hour=23, minute=59),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=hofpunkt,
            day_of_week=1,
            open_time=datetime.time(hour=0),
            close_time=datetime.time(hour=8, minute=0),
        )

        warenhaus = PickupLocationFactory.create(
            name="Grünes Warenhaus",
            latitude=47.683342,
            longitude=11.575253,
            location_route=lenggriesser_route,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=warenhaus,
            capacity=16,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=warenhaus,
            capacity=26,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=warenhaus,
            day_of_week=4,
            open_time=datetime.time(hour=10),
            close_time=datetime.time(hour=13, minute=0),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=warenhaus,
            day_of_week=4,
            open_time=datetime.time(hour=14, minute=30),
            close_time=datetime.time(hour=18, minute=30),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=warenhaus,
            day_of_week=5,
            open_time=datetime.time(hour=8, minute=0),
            close_time=datetime.time(hour=13, minute=0),
        )

        hochalmstrasse = PickupLocationFactory.create(
            name="Hochalmstraße Lenggries",
            latitude=47.675942,
            longitude=11.5773619,
            location_route=lenggriesser_route,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=hochalmstrasse,
            capacity=6,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=hochalmstrasse,
            capacity=11,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=hochalmstrasse,
            day_of_week=4,
            open_time=datetime.time(hour=12),
            close_time=datetime.time(hour=21, minute=0),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=hochalmstrasse,
            day_of_week=5,
            open_time=datetime.time(hour=7),
            close_time=datetime.time(hour=18, minute=0),
        )

        schlossweg = PickupLocationFactory.create(
            name="Greiling",
            latitude=47.7628852,
            longitude=11.6096926,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=schlossweg,
            capacity=5,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=schlossweg,
            capacity=15,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=schlossweg,
            day_of_week=4,
            open_time=datetime.time(hour=15),
            close_time=datetime.time(hour=23, minute=59),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=schlossweg,
            day_of_week=5,
            open_time=datetime.time(hour=0),
            close_time=datetime.time(hour=23, minute=59),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=schlossweg,
            day_of_week=6,
            open_time=datetime.time(hour=15),
            close_time=datetime.time(hour=20, minute=0),
        )

        hotel = PickupLocationFactory.create(
            name="Bad Heilbrunn",
            latitude=47.7452572,
            longitude=11.4602164,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=hotel,
            capacity=5,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=hotel,
            capacity=10,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=hotel,
            day_of_week=4,
            open_time=datetime.time(hour=16),
            close_time=datetime.time(hour=20, minute=0),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=hotel,
            day_of_week=5,
            open_time=datetime.time(hour=7),
            close_time=datetime.time(hour=16, minute=0),
        )

        penzberg = PickupLocationFactory.create(
            name="Penzberg",
            latitude=47.751751,
            longitude=11.3762038,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=penzberg,
            capacity=15,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=penzberg,
            capacity=20,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=penzberg,
            day_of_week=4,
            open_time=datetime.time(hour=16),
            close_time=datetime.time(hour=18, minute=30),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=penzberg,
            day_of_week=5,
            open_time=datetime.time(hour=8, minute=30),
            close_time=datetime.time(hour=14, minute=0),
        )

        tutzing = PickupLocationFactory.create(
            name="Tutzing",
            latitude=47.9099578,
            longitude=11.2804248,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="kleine Kiste",
            pickup_location=tutzing,
            capacity=5,
        )
        PickupLocationBasketCapacity.objects.create(
            basket_size_name="normale Kiste",
            pickup_location=tutzing,
            capacity=15,
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=tutzing,
            day_of_week=4,
            open_time=datetime.time(hour=16, minute=30),
            close_time=datetime.time(hour=19, minute=0),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=tutzing,
            day_of_week=5,
            open_time=datetime.time(hour=7, minute=0),
            close_time=datetime.time(hour=17, minute=30),
        )

    @classmethod
    def generate_pickup_locations_for_l2g(cls):
        ernteanteile = ProductType.objects.get(name="Ernteanteil")

        hof = PickupLocationFactory.create(
            name="Biohof Dickendorf",
            latitude=53.2731785,
            longitude=10.3741809,
            street="Vögelser Straße 25",
            postcode="21339",
            city="Lüneburg-Ochtmissen",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=hof, max_capacity=1000, product_type=ernteanteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=hof,
            day_of_week=3,
            open_time=datetime.time(hour=15),
            close_time=datetime.time(hour=20),
        )

    @classmethod
    def generate_pickup_locations_for_mm(cls):
        ernteanteile = ProductType.objects.get(name="Ernteanteil")

        wirgarten = PickupLocationFactory.create(
            name="WirGarten Lüneburg",
            latitude=53.2731785,
            longitude=10.3741809,
            street="Vögelser Straße 25",
            postcode="21339",
            city="Lüneburg-Ochtmissen",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=wirgarten, max_capacity=30, product_type=ernteanteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=wirgarten,
            day_of_week=3,
            open_time=datetime.time(hour=8),
            close_time=datetime.time(hour=17),
        )

        edeka = PickupLocationFactory.create(
            name="Edeka Bergmann",
            latitude=53.2443079,
            longitude=10.3996325,
            street="Sülfmeisterstraße 3",
            postcode="21335",
            city="Lüneburg",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=edeka, max_capacity=60, product_type=ernteanteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=edeka,
            day_of_week=3,
            open_time=datetime.time(hour=8),
            close_time=datetime.time(hour=20),
        )

        fluse = PickupLocationFactory.create(
            name="Wohnprojekt Fluse",
            latitude=53.2541747,
            longitude=10.4238272,
            street="Meisterweg 100",
            postcode="21337",
            city="Lüneburg",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=fluse, max_capacity=60, product_type=ernteanteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=fluse,
            day_of_week=3,
            open_time=datetime.time(hour=1),
            close_time=datetime.time(hour=18, minute=30),
        )

        frohnatur = PickupLocationFactory.create(
            name="FrohNatur",
            latitude=53.2476476,
            longitude=10.3533381,
            street="An der Eulenburg 28",
            postcode="21391",
            city="Reppenstedt",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=frohnatur, max_capacity=30, product_type=ernteanteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=frohnatur,
            day_of_week=2,
            open_time=datetime.time(hour=13),
            close_time=datetime.time(hour=18),
        )

        garage = PickupLocationFactory.create(
            name="Garage am Finkenberg",
            latitude=53.2421706,
            longitude=10.3937467,
            street="Finkenberg 1",
            postcode="21339",
            city="Lüneburg",
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=garage, max_capacity=None, product_type=ernteanteile
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=garage,
            day_of_week=2,
            open_time=datetime.time(hour=15, minute=30),
            close_time=datetime.time(hour=23, minute=59),
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=garage,
            day_of_week=3,
            open_time=datetime.time(hour=13),
            close_time=datetime.time(hour=18),
        )

    @classmethod
    def generate_pickup_locations_for_bakery(cls):
        brotanteil = ProductType.objects.get(name=BREAD_PRODUCT_TYPE_NAME)
        for name, latitude, longitude, day_of_week, max_capacity in [
            ("Hofbäckerei", 47.7603882, 11.5542721, 1, 80),
            ("Marktstand Tölz", 47.7574811, 11.5690170, 1, 40),
            ("Dorfladen Lenggries", 47.6836000, 11.5704000, 4, 30),
            ("Bahnhofskiosk Bad Tölz", 47.7412000, 11.5556000, 4, None),
        ]:
            pickup_location = PickupLocationFactory.create(
                name=name, latitude=latitude, longitude=longitude
            )
            PickupLocationCapabilityFactory.create(
                pickup_location=pickup_location,
                max_capacity=max_capacity,
                product_type=brotanteil,
            )
            PickupLocationOpeningTime.objects.create(
                pickup_location=pickup_location,
                day_of_week=day_of_week,
                open_time=datetime.time(hour=8),
                close_time=datetime.time(hour=18),
            )
