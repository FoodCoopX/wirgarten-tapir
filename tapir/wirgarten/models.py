import datetime
from functools import partial

from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import (
    F,
    Index,
    JSONField,
    OuterRef,
    Q,
    Subquery,
    Sum,
    UniqueConstraint,
)
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from localflavor.generic.models import IBANField
from phonenumber_field.modelfields import PhoneNumberField

from tapir.accounts.models import TapirUser
from tapir.accounts.services.email_normaliser import EmailNormaliser
from tapir.core.models import TapirModel
from tapir.log.models import LogEntry, UpdateModelLogEntry
from tapir.subscriptions.config import NOTICE_PERIOD_UNIT_OPTIONS
from tapir.utils.models import CountryField
from tapir.wirgarten.constants import (
    NO_DELIVERY,
    DeliveryCycle,
    OPTIONS_WEEKDAYS,
    ProductTaxCategory,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import format_currency, format_date, get_today

PICKUP_LOCATION_START_DATE_HELP_TEXT = (
    "Leer = ab sofort verfügbar. Neuanlagen nur an einem Montag möglich."
)
PICKUP_LOCATION_END_DATE_HELP_TEXT = (
    "Leer = dauerhaft verfügbar. Schließen nur an einem Sonntag möglich."
)


class LocationRoute(TapirModel):
    """
    Groups pickup locations that are supplied together.
    """

    name = models.TextField(_("Name"), max_length=150, unique=True)

    def __str__(self):
        return self.name


class PickupLocation(TapirModel):
    """
    This is a place where a Member can pick up his/her products.
    """

    name = models.TextField(_("Name"), max_length=150)
    latitude = models.DecimalField(
        _("Breitengrad"),
        decimal_places=10,
        max_digits=12,
        null=True,
        blank=True,
    )
    longitude = models.DecimalField(
        _("Längengrad"),
        decimal_places=10,
        max_digits=12,
        null=True,
        blank=True,
    )
    street = models.CharField(_("Straße und Hausnummer"), max_length=150)
    street_2 = models.CharField(_("Adresszusatz"), max_length=150, blank=True)
    postcode = models.CharField(_("Postleitzahl"), max_length=32)
    city = models.CharField(_("Ort"), max_length=50)
    info = models.CharField(_("Additional info"), max_length=3000, blank=True)
    access_code = models.CharField(_("Access Code"), max_length=20, blank=True)
    messenger_group_link = models.CharField(
        _("Messenger Group Link"), max_length=150, blank=True
    )
    contact_name = models.CharField(
        _("Name of the contact"), max_length=150, blank=True
    )
    photo_link = models.CharField(_("Photo Link"), max_length=512, blank=True)
    location_route = models.ForeignKey(
        LocationRoute, blank=True, null=True, on_delete=models.SET_NULL
    )
    route_info = models.CharField(_("Driver/Route info"), max_length=3000, blank=True)
    start_date = models.DateField(
        _("Available from"),
        null=True,
        blank=True,
        help_text=_(PICKUP_LOCATION_START_DATE_HELP_TEXT),
    )  # null = active from the beginning
    end_date = models.DateField(
        _("Available until"),
        null=True,
        blank=True,
        help_text=_(PICKUP_LOCATION_END_DATE_HELP_TEXT),
    )  # null = active forever
    show_details_in_basket_totals_export = models.BooleanField(
        _("Im Gesamtkistenanzahls-Zettel Details anzeigen"),
        default=False,
    )
    is_home_delivery = models.BooleanField(_("Hauslieferung"), default=False)
    hidden_in_bestell_wizard = models.BooleanField(
        _("Im BestellWizard verstecken"), default=False
    )

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["name"],
                name="unique_pickup_location_name",
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def opening_times_html(self):
        result = "<table>"
        last_day = None
        for ot in PickupLocationOpeningTime.objects.filter(
            pickup_location_id=self.id
        ).order_by("day_of_week"):
            open_time = ot.open_time.strftime("%H:%M")
            close_time = ot.close_time.strftime("%H:%M")

            result += f"""<tr>
                <th style='font-weight: semibold'>{OPTIONS_WEEKDAYS[ot.day_of_week][1][0:2] if ot.day_of_week != last_day else ""}</td>
                <td style='padding-left:2em; text-align:right'>{open_time}-{close_time}</td>
                </tr>"""
            last_day = ot.day_of_week
        return result + "</table>"

    @property
    def opening_times_html_small(self):
        formatted_times = []
        for opening_time in PickupLocationOpeningTime.objects.filter(
            pickup_location_id=self.id
        ).order_by("day_of_week"):
            open_time = opening_time.open_time.strftime("%H:%M")
            close_time = opening_time.close_time.strftime("%H:%M")

            formatted_times.append(
                f"<span style='font-weight: semibold'>{OPTIONS_WEEKDAYS[opening_time.day_of_week][1][0:2]} </span><span'>{open_time}-{close_time}</span>"
            )
        return ", ".join(formatted_times)


class PickupLocationOpeningTime(TapirModel):
    pickup_location = models.ForeignKey(
        "PickupLocation",
        on_delete=models.CASCADE,
        related_name="opening_times",
    )
    day_of_week = models.PositiveSmallIntegerField(
        choices=OPTIONS_WEEKDAYS,
    )
    open_time = models.TimeField()
    close_time = models.TimeField()


class GrowingPeriod(TapirModel):
    """
    The growing period for the WirGarten site. Usually the growing period starts on 1st of March, and ends in the end of next February.
    """

    start_date = models.DateField()
    end_date = models.DateField()
    weeks_without_delivery = ArrayField(
        base_field=models.IntegerField(
            validators=[MinValueValidator(1), MaxValueValidator(53)]
        ),
        default=list,
        blank=True,
    )
    max_jokers_per_member = models.IntegerField(default=4)
    joker_restrictions = models.CharField(default="disabled", max_length=1024)
    is_available_in_bestell_wizard = models.BooleanField(default=True)

    def __str__(self):
        return f"{format_date(self.start_date)} - {format_date(self.end_date)}"


class ProductType(TapirModel):
    """
    This is the type of the product, e.g. harvest share, chicken share, ...
    """

    name = models.CharField(max_length=128, null=False, verbose_name=_("Produkt Name"))
    delivery_cycle = models.CharField(
        max_length=16,
        choices=DeliveryCycle,
        null=False,
        default=NO_DELIVERY[0],
        verbose_name=_("Lieferzyklus"),
    )
    contract_link = models.CharField(
        max_length=512,
        null=True,
        blank=True,
        verbose_name=_("Link zu den Vertragsgrundsätzen"),
    )
    icon_link = models.CharField(
        max_length=512,
        null=True,
        blank=True,
        verbose_name=_("Link zum Icon"),
    )
    single_subscription_only = models.BooleanField(
        default=False, verbose_name=_("Nur Einzelabonnement erlaubt")
    )
    is_affected_by_jokers = models.BooleanField(
        default=True, verbose_name=_("Nimmt am Joker-Verfahren teil")
    )
    subscriptions_have_end_dates = models.BooleanField(
        default=True,
        verbose_name=_("Verträge haben ein End-Datum"),
        help_text=_(
            "Bestimmte Produkte wie Vereinsmitgliedschaften laufen permanent bis sie gekündigt werden und "
            "haben nicht zwangsläufig ein End-Datum. "
            "Solche Produkte sind nicht mit Vertragsperiode verbunden."
        ),
    )
    must_be_subscribed_to = models.BooleanField(
        default=False,
        verbose_name=_("Muss gezeichnet werden"),
        help_text=_(
            "Ob es Pflicht ist, ein Abonnement an dieses Produkt zu zu zeichnen."
        ),
    )
    description_bestellwizard_short = models.TextField(
        default="",
        verbose_name=_(
            "Beschreibung im Bestellwizard bei der erste Seite (Produkt-Typ Auswahl)"
        ),
    )
    description_bestellwizard_long = models.TextField(
        default="",
        verbose_name=_(
            "Beschreibung im Bestellwizard bei der Produkt-Spezifische Seite"
        ),
    )
    order_in_bestellwizard = models.IntegerField(
        default=1,
        verbose_name=_("Reihenfolge im BestellWizard (kleiner ist früher)"),
    )
    force_waiting_list = models.BooleanField(default=False)
    title_bestellwizard_intro = models.CharField(max_length=512, default="")
    title_bestellwizard_product_choice = models.CharField(max_length=512, default="")
    background_image_in_bestellwizard = models.CharField(max_length=512, default="")
    tax_category = models.CharField(
        max_length=16,
        choices=ProductTaxCategory.choices,
        default=ProductTaxCategory.TAX_RATE,
        verbose_name=_("Steuerkategorie"),
    )

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["name"],
                name="unique_product_Type",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.delivery_cycle})"


class PickupLocationCapability(TapirModel):
    """
    The availability of a product at a certain pickup location.
    """

    product_type = models.ForeignKey(ProductType, null=False, on_delete=models.CASCADE)
    max_capacity = models.PositiveSmallIntegerField(
        null=True
    )  # This is the capacity in NUMBER of M equivalent share, not the capacity in COST of M equivalent share.
    pickup_location = models.ForeignKey(
        PickupLocation, null=False, on_delete=models.CASCADE
    )

    def __str__(self):
        return f"Location:{self.pickup_location.name} ProductType:{self.product_type.name} Capacity:{self.max_capacity}"


class DeliveryExceptionPeriod(TapirModel):
    """
    Defines a period in which no delivery of a certain product takes place.
    """

    start_date = models.DateField(null=False)
    end_date = models.DateField(null=False)
    product_type = models.ForeignKey(ProductType, null=True, on_delete=models.CASCADE)
    comment = models.CharField(max_length=128, null=False, default="")


class ProductCapacity(TapirModel):
    """
    This is used to configure how much of a ProductType can be sold in a growing period.
    """

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["period", "product_type"],
                name="unique_period_type",
            ),
        ]

    period = models.ForeignKey(GrowingPeriod, null=False, on_delete=models.CASCADE)
    product_type = models.ForeignKey(ProductType, null=False, on_delete=models.CASCADE)
    capacity = models.DecimalField(decimal_places=4, max_digits=20, null=False)

    indexes = [Index(fields=["period"], name="idx_productcapacity_period")]

    def __str__(self):
        return f"{self.period} - {self.product_type} - {self.capacity}"


class MemberQuerySet(models.QuerySet):
    def with_active_subscription(self, reference_date: datetime.date | None = None):
        from tapir.wirgarten.service.products import get_active_subscriptions

        return self.filter(
            id__in=get_active_subscriptions(reference_date)
            .values_list("member", flat=True)
            .distinct()
        )

    def without_active_subscription(self, reference_date: datetime.date | None = None):
        return self.exclude(
            id__in=Member.objects.with_active_subscription(reference_date)
        ).distinct()

    def with_shares(self, reference_date: datetime.date | None = None):
        if reference_date is None:
            reference_date = get_today()

        members_with_nb_shares_annotation = Member.objects.annotate(
            total_shares=models.Sum(
                models.Case(
                    models.When(
                        coopsharetransaction__valid_at__lte=reference_date,
                        then=models.F("coopsharetransaction__quantity"),
                    ),
                    default=0,
                    output_field=models.IntegerField(),
                )
            )
        )

        return self.filter(
            id__in=members_with_nb_shares_annotation.filter(total_shares__gte=1)
        )

    def without_shares(self, reference_date: datetime.date | None = None):
        return self.exclude(
            id__in=Member.objects.with_shares(reference_date)
        ).distinct()

    def needing_banking_data(self):
        return self.filter(
            models.Q(iban__isnull=True)
            | models.Q(iban="")
            | models.Q(account_owner__isnull=True)
            | models.Q(account_owner="")
            | models.Q(sepa_consent__isnull=True)
        )


class MemberManager(models.Manager.from_queryset(MemberQuerySet)):
    @staticmethod
    def normalize_email(email: str):
        return EmailNormaliser.normalise(email)


class Member(TapirUser):
    """
    A member of WirGarten. Usually a member has coop shares and optionally other subscriptions.
    """

    objects = MemberManager()

    account_owner = models.CharField(_("Account owner"), max_length=150, null=True)
    iban = IBANField(_("IBAN"), null=True)
    sepa_consent = models.DateTimeField(_("SEPA Consent"), null=True)
    withdrawal_consent = models.DateTimeField(
        _("Right of withdrawal consent"), null=True
    )
    privacy_consent = models.DateTimeField(_("Privacy consent"), null=True)
    created_at = models.DateTimeField(auto_now_add=True, null=False)
    member_no = models.IntegerField(_("Mitgliedsnummer"), unique=True, null=True)
    is_student = models.BooleanField(_("Student*in"), default=False)
    pseudonym = models.CharField(_("Pseudonym"), max_length=150, blank=True)
    has_received_membership_started_mail = models.BooleanField(default=False)
    delivery_same_as_billing_address = models.BooleanField(default=True)
    delivery_street = models.CharField(max_length=150, blank=True)
    delivery_street_2 = models.CharField(max_length=150, blank=True)
    delivery_postcode = models.CharField(max_length=32, blank=True)
    delivery_city = models.CharField(max_length=50, blank=True)
    delivery_country = CountryField(blank=True, default="DE")
    delivery_drop_off_location = models.CharField(max_length=255, blank=True)

    @property
    def pickup_location(self):
        return self.get_pickup_location()

    def get_pickup_location(self, reference_date=None):
        if reference_date is None:
            reference_date = get_today()

        all_locations = self.memberpickuplocation_set.all()

        # If there's only one pickup_location, return it regardless of its valid_from date
        if all_locations.count() == 1:
            return all_locations.first().pickup_location
        else:
            member_pickup_location_object = (
                self.memberpickuplocation_set.filter(
                    valid_from__lte=reference_date
                ).order_by("-valid_from")
            ).first()

            if member_pickup_location_object is None:
                return None

            return member_pickup_location_object.pickup_location

    def coop_shares_total_value(self):
        today = get_today()
        return (
            self.coopsharetransaction_set.filter(valid_at__lte=today).aggregate(
                total_value=Sum(F("quantity") * F("share_price"))
            )["total_value"]
            or 0.0
        )

    @property
    def coop_shares_quantity(self):
        today = get_today()
        return (
            self.coopsharetransaction_set.filter(valid_at__lte=today).aggregate(
                quantity=Sum(F("quantity"))
            )["quantity"]
            or 0
        )

    def monthly_payment(self):
        from tapir.wirgarten.service.products import get_active_subscriptions

        today = get_today()
        return (
            get_active_subscriptions()
            .filter(member_id=self.id)
            .annotate(
                product_price=Subquery(
                    ProductPrice.objects.filter(
                        product_id=OuterRef("product_id"), valid_from__lte=today
                    )
                    .order_by("-valid_from")
                    .values("price")[:1],
                    output_field=models.FloatField(),
                ),
            )
            .aggregate(
                total_value=Sum(
                    F("product_price") * F("quantity") * (1 + F("solidarity_price"))
                )
            )["total_value"]
        )

    def __str__(self):
        return f"[{self.member_no or '---'}] {self.first_name} {self.last_name} ({self.email})"


class MemberPickupLocation(TapirModel):
    class Meta:
        unique_together = (
            "member",
            "valid_from",
        )

    member = models.ForeignKey(Member, on_delete=models.CASCADE)
    pickup_location = models.ForeignKey(
        PickupLocation, on_delete=models.PROTECT, null=True
    )
    valid_from = models.DateField()

    def __str__(self):
        return f"{self.member} - {self.pickup_location} ({self.valid_from})"


class Product(TapirModel):
    """
    This is a specific product variation, like "Harvest Shares - M".
    """

    type = models.ForeignKey(
        ProductType, on_delete=models.DO_NOTHING, editable=False, null=False
    )
    name = models.CharField(max_length=128, editable=True, null=False)
    deleted = models.BooleanField(default=False)
    base = models.BooleanField(default=False, null=True)
    description_in_bestellwizard = models.TextField(default="", blank=True)
    url_of_image_in_bestellwizard = models.URLField(default="", blank=True)
    capacity = models.PositiveIntegerField(null=True, blank=False)
    min_coop_shares = models.IntegerField(default=0)
    hidden_in_bestell_wizard = models.BooleanField(default=False)
    solidarity_choices = models.CharField(max_length=512, default="", blank=True)

    def clean(self):
        # Check if there is exactly one base product per ProductType
        base_products = Product.objects.filter(type=self.type, base=True)

        if self.base:
            if base_products.exists() and not base_products.filter(id=self.id).exists():
                raise ValidationError(
                    "There can be only one base product per ProductType."
                )
        else:
            if not base_products.exists() or base_products.filter(id=self.id).exists():
                raise ValidationError(
                    "There must be exactly one base product per ProductType."
                )

    class Meta:
        indexes = [Index(fields=["type"], name="idx_product_type")]
        constraints = [
            UniqueConstraint(
                fields=["name"],
                condition=Q(deleted=False),
                name="unique_non_deleted_product_name",
            )
        ]

    def __str__(self):
        return self.name


class ProductPrice(TapirModel):
    """
    Price for a product. A product is only valid to use if it has a price.
    """

    product = models.ForeignKey(
        Product, on_delete=models.DO_NOTHING, editable=False, null=False
    )
    price = models.DecimalField(
        decimal_places=2, max_digits=8, editable=False, null=False
    )
    size = models.DecimalField(
        decimal_places=4, max_digits=8, editable=False, null=False
    )
    valid_from = models.DateField(null=False, editable=False)

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["product", "valid_from"],
                name="unique_product_price_date",
            )
        ]
        indexes = [
            Index(fields=["product"], name="idx_productprice_product"),
            Index(fields=["-valid_from"], name="idx_productprice_valid_from"),
        ]

    def __str__(self):
        return f"{self.product} - {self.price} - {self.size} - {self.valid_from} -{self.id}"


class MandateReference(models.Model):
    """
    The mandate reference is generated for the SEPA payments.
    """

    ref = models.CharField(primary_key=True, max_length=35)
    member = models.ForeignKey(Member, on_delete=models.DO_NOTHING, null=False)
    start_ts = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [Index(fields=["member"], name="idx_mandatereference_mamber")]

    def __str__(self):
        return f"{self.member}: {self.ref}, {format_date(self.start_ts)}"


class Payable:
    """
    Interface to define how to calculate the total amount.
    """

    def total_price(self, *_, **__):
        raise NotImplementedError(
            "You need to implement total_price() if you use the PayableMixin!"
        )


class AdminConfirmableMixin(models.Model):
    """
    Mixin to add an admin confirmation field to a model.
    """

    admin_confirmed = models.DateTimeField(null=True)
    auto_confirmed = models.DateTimeField(null=True)

    class Meta:
        abstract = True


class Subscription(TapirModel, AdminConfirmableMixin):
    """
    A subscription for a member.
    """

    class PriceMode(models.TextChoices):
        STANDARD = "standard", "Standardbetrag"
        CUSTOM = "custom", "Personalisierter Betrag"
        FREE = "free", "Beitragsbefreit"
        BIDDING_ROUND_BID = "bidding_round_bid", "Bietrunde: Gebot"
        BIDDING_ROUND_AUTO_RENEWED = (
            "bidding_round_auto_renewed",
            "Bietrunde: Auto-Verlängert",
        )

    member = models.ForeignKey(Member, on_delete=models.DO_NOTHING, null=False)
    product = models.ForeignKey(Product, on_delete=models.DO_NOTHING, null=False)
    period = models.ForeignKey(GrowingPeriod, on_delete=models.DO_NOTHING, null=True)
    quantity = models.PositiveSmallIntegerField(null=False)
    start_date = models.DateField(null=False)
    end_date = models.DateField(null=False)
    cancellation_ts = models.DateTimeField(null=True)
    mandate_ref = models.ForeignKey(
        MandateReference, on_delete=models.DO_NOTHING, null=False
    )
    consent_ts = models.DateTimeField(null=True)
    withdrawal_consent_ts = models.DateTimeField(null=True)
    trial_disabled = models.BooleanField(default=False)
    trial_end_date_override = models.DateField(null=True)
    price_override = models.DecimalField(
        decimal_places=2, max_digits=8, null=True, blank=True
    )
    price_mode = models.CharField(
        max_length=32,
        choices=PriceMode.choices,
        default=PriceMode.STANDARD,
    )
    notice_period_duration = models.IntegerField()
    notice_period_unit = models.CharField(
        choices=NOTICE_PERIOD_UNIT_OPTIONS, max_length=20
    )
    cancellation_admin_confirmed = models.DateTimeField(null=True)

    class Meta:
        indexes = [
            models.Index(fields=["period_id"]),
            models.Index(fields=["-created_at"]),
            models.Index(fields=["start_date"]),
            models.Index(fields=["end_date"]),
            models.Index(fields=["member"]),
        ]

    def get_used_capacity(self, cache: dict):
        today = get_today(cache=cache)
        if not hasattr(self, "_used_capacity"):
            from tapir.wirgarten.service.products import get_product_price

            current_product_price = get_product_price(
                product=self.product, reference_date=today, cache=cache
            )

            self._used_capacity = current_product_price.size * self.quantity

        return self._used_capacity

    def clean(self):
        if self.end_date is not None and self.start_date >= self.end_date:
            raise ValidationError({"start_date": "Start date must be before end date."})

    def __str__(self):
        return (
            f"{self.quantity} × {self.product.name}; "
            f"from {self.start_date} to {self.end_date}"
        )

    def short_str(self):
        return f"{self.quantity}×{self.product.name}"

    def long_str(self):
        return (
            f"{self.quantity} × {self.product.name} "
            f"({format_date(self.start_date)} - {format_date(self.end_date)})"
        )


class ExportedFile(TapirModel):
    """
    An exported file (blob in DB).
    """

    class FileType(models.TextChoices):
        CSV = "csv", _("CSV")
        PDF = "pdf", _("PDF")
        XML = "xml", _("XML")

    name = models.CharField(max_length=256, null=False)
    type = models.CharField(max_length=8, choices=FileType.choices, null=False)
    file = models.BinaryField(null=False)

    def __str__(self):
        return f"{self.type}, {self.created_at}"


class PaymentTransaction(TapirModel):
    """
    A payment transaction. This is usually created once a month by a task, when the payments are due.
    The relevant payments must reference the transaction in the same step.
    """

    csv_file = models.ForeignKey(
        ExportedFile, on_delete=models.PROTECT, related_name="transaction_csv"
    )
    xml_file = models.ForeignKey(
        ExportedFile,
        on_delete=models.PROTECT,
        related_name="transaction_xml",
        null=True,
    )
    type = models.CharField(max_length=100)
    month = models.DateField()


class Payment(TapirModel):
    """
    A payment. Usually payments are created in DB when they are due, but also when the admin edits a future payment.
    If the sepa_payments reference is set, the payment cannot be changed anymore, because it was exported for the bank already.
    """

    class PaymentStatus(models.TextChoices):
        OPEN = "OPEN", _("Offen")
        EXPORTED = "EXPORTED", _("An Bank gemeldet")
        # A payment that was actually paid; the payment reconciliation / mark-paid action sets it.
        PAID = "PAID", _("Bezahlt")

    due_date = models.DateField()
    mandate_ref = models.ForeignKey(MandateReference, on_delete=models.DO_NOTHING)
    amount = models.DecimalField(decimal_places=2, max_digits=8)
    status = models.CharField(
        max_length=8,
        choices=PaymentStatus.choices,
        default=PaymentStatus.OPEN,
    )
    # Set together with status=PAID: the day the money was actually received or paid out.
    paid_on = models.DateField(null=True, blank=True)
    transaction = models.ForeignKey(
        PaymentTransaction, on_delete=models.DO_NOTHING, null=True
    )
    excluded_from_export = models.BooleanField(default=False)
    type = models.CharField(max_length=64)
    subscription_payment_range_start = models.DateField(null=True)
    subscription_payment_range_end = models.DateField(null=True)
    # Only set for delivery-charge payments: identifies which pickup location the
    # charge belongs to, so payments stay distinguishable per location and the
    # already_paid idempotency can be scoped per location.
    pickup_location = models.ForeignKey(
        PickupLocation, on_delete=models.DO_NOTHING, null=True
    )
    # Only set for coop share payments
    coop_share_transaction = models.ForeignKey(
        "CoopShareTransaction",
        on_delete=models.SET_NULL,
        null=True,
        related_name="payments",
    )
    association_deposit_transaction = models.ForeignKey(
        "associations.AssociationDepositTransaction",
        on_delete=models.SET_NULL,
        null=True,
        related_name="payments",
    )
    # Only set if the coop shares are paid in instalments
    instalment_number = models.PositiveSmallIntegerField(null=True)
    calculation_explanation = models.TextField(blank=True, default="")

    class Meta:
        indexes = [
            Index(fields=["mandate_ref"], name="idx_payment_mandate_ref"),
            Index(fields=["due_date"], name="idx_payment_due_date"),
        ]

    def __str__(self):
        return f"{format_currency(self.amount)} €, due_date:{self.due_date}, type:{self.type}, range:{self.subscription_payment_range_start} to {self.subscription_payment_range_end}, member:{self.mandate_ref.member}"


class CoopShareTransaction(TapirModel, Payable, AdminConfirmableMixin):
    """
    The CoopShareTransaction model represents a transaction related to cooperative shares. It provides a way to track various types of transactions that can occur within a cooperative, such as purchasing, canceling, transferring out, and transferring in shares.

    Attributes:
        transaction_type (CharField): The type of transaction (PURCHASE, CANCELLATION, TRANSFER_OUT, TRANSFER_IN).
        member (ForeignKey): The member associated with the transaction.
        quantity (SmallIntegerField): The quantity of shares involved in the transaction. Must be positive for PURCHASE and TRANSFER_IN, and negative for CANCELLATION and TRANSFER_OUT.
        share_price (DecimalField): The price of a single share at the time of the transaction.
        timestamp (DateTimeField): The date and time when the transaction was created.
        valid_at (DateField): The date when the transaction becomes valid.
        mandate_ref (ForeignKey): The reference to a mandate associated with the transaction (optional).
        transfer_member (ForeignKey): The member associated with the share transfer (TRANSFER_OUT, TRANSFER_IN transactions only).
    """

    class CoopShareTransactionType(models.TextChoices):
        PURCHASE = "purchase", _("Zeichnung von Anteilen")
        CANCELLATION = "cancellation", _("Kündigung von Anteilen")
        TRANSFER_OUT = "transfer_out", _("Abgabe von Anteilen")
        TRANSFER_IN = "transfer_in", _("Empfang von Anteilen")

    transaction_type = models.CharField(
        max_length=30, choices=CoopShareTransactionType.choices, null=False
    )
    member = models.ForeignKey(Member, on_delete=models.DO_NOTHING, null=False)
    quantity = models.SmallIntegerField(null=False)
    share_price = models.DecimalField(max_digits=5, decimal_places=2, null=False)
    timestamp = models.DateTimeField(default=partial(timezone.now), null=False)
    valid_at = models.DateField(null=False)
    mandate_ref = models.ForeignKey(
        MandateReference, on_delete=models.DO_NOTHING, null=True
    )
    transfer_member = models.ForeignKey(
        Member, on_delete=models.DO_NOTHING, null=True, related_name="transfer_member"
    )

    @property
    def total_price(self, *_, **__):
        return self.quantity * self.share_price

    def clean(self):
        # Call the parent class's clean method to ensure any default validation is performed.
        super().clean()

        # Validate the quantity based on the transaction_type.
        if (
            self.transaction_type
            in [
                self.CoopShareTransactionType.CANCELLATION,
                self.CoopShareTransactionType.TRANSFER_OUT,
            ]
            and self.quantity >= 0
        ):
            raise ValidationError(
                {
                    "quantity": _(
                        "For CANCELLATION and TRANSFER_OUT, the quantity must be negative."
                    )
                }
            )
        elif (
            self.transaction_type
            in [
                self.CoopShareTransactionType.PURCHASE,
                self.CoopShareTransactionType.TRANSFER_IN,
            ]
            and self.quantity <= 0
        ):
            raise ValidationError(
                {
                    "quantity": _(
                        "For PURCHASE and TRANSFER_IN, the quantity must be positive."
                    )
                }
            )

        if (
            self.transaction_type
            in [
                self.CoopShareTransactionType.TRANSFER_IN,
                self.CoopShareTransactionType.TRANSFER_OUT,
            ]
            and self.transfer_member is None
        ):
            raise ValidationError(
                {
                    "transfer_member": _(
                        "For TRANSFER_OUT and TRANSFER_IN, the transfer_member must be set."
                    )
                }
            )

    def __str__(self):
        prefix = f"[{format_date(self.timestamp)}] {abs(self.quantity)} Genossenschaftsanteile"
        if self.transaction_type == self.CoopShareTransactionType.PURCHASE:
            suffix = "gezeichnet"
        elif self.transaction_type == self.CoopShareTransactionType.CANCELLATION:
            suffix = "gekündigt"
        elif self.transaction_type == self.CoopShareTransactionType.TRANSFER_OUT:
            suffix = f"übertragen an {self.transfer_member}"
        elif self.transaction_type == self.CoopShareTransactionType.TRANSFER_IN:
            suffix = f"empfangen von {self.transfer_member}"
        else:
            suffix = f"Unknown transaction type ({self.transaction_type})"
        return f"{prefix} {suffix} - Valid at:{self.valid_at} - Member:{self.member}"


class Deliveries(TapirModel):
    """
    History of deliveries.
    """

    member = models.ForeignKey(Member, on_delete=models.DO_NOTHING, null=False)
    delivery_date = models.DateField(null=False)
    pickup_location = models.ForeignKey(
        PickupLocation, on_delete=models.DO_NOTHING, null=False
    )


class TaxRate(TapirModel):
    """
    Tax rates per product type. This has no influence on the gross price, it is only used to calculate the tax amount from the gross price.
    """

    product_type = models.ForeignKey(ProductType, on_delete=models.CASCADE, null=False)
    tax_rate = models.FloatField(
        null=False,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
    )
    valid_from = models.DateField(null=False, default=partial(datetime.date.today))

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["product_type", "valid_from"],
                name="unique_tax_rate_product_type_valid_from",
            )
        ]
        indexes = [Index(fields=["product_type"], name="idx_tax_rate_product_type")]


class EditFuturePaymentLogEntry(UpdateModelLogEntry):
    """
    This log entry is created whenever an admin manually changes the amount of a future payment.
    """

    template_name = "wirgarten/log/edit_future_payment_log_entry.html"

    comment = models.CharField(null=False, blank=False, max_length=256)

    def populate(
        self,
        old_frozen=None,
        new_frozen=None,
        old_model=None,
        new_model=None,
        comment=None,
        **kwargs,
    ):
        super(EditFuturePaymentLogEntry, self).populate(
            old_frozen=old_frozen,
            new_frozen=new_frozen,
            old_model=old_model,
            new_model=new_model,
        )
        self.comment = comment
        return self


class TransferCoopSharesLogEntry(LogEntry):
    """
    Documents the transfer of coop shares from 'user' to 'target_member'.
    """

    template_name = "wirgarten/log/transfer_coop_shares_log_entry.html"

    target_member = models.ForeignKey(Member, on_delete=models.DO_NOTHING, null=False)
    quantity = models.PositiveSmallIntegerField()

    def populate(
        self, actor=None, user=None, target_member=None, quantity=None, **kwargs
    ):
        super(TransferCoopSharesLogEntry, self).populate(actor=actor, user=user)
        self.target_member = target_member
        self.quantity = quantity
        return self


class ReceivedCoopSharesLogEntry(TransferCoopSharesLogEntry):
    """
    Same as TransferCoopSharesLogEntry, but user and target_member are switched. Then you have a log entry for both sides of the transaction.
    """

    template_name = "wirgarten/log/received_coop_shares_log_entry.html"


class SubscriptionChangeLogEntry(LogEntry):
    """
    This log entry is created whenever a Subscription is created or cancelled.
    """

    template_name = "wirgarten/log/subscription_log_entry.html"

    class SubscriptionChangeLogEntryType(models.TextChoices):
        ADDED = "ADDED", _("Vertragsabschluss")
        CANCELLED = "CANCELLED", _("Kündigung")
        RENEWED = "RENEWED", _("Verlängerung")
        NOT_RENEWED = "NOT_RENEWED", _("Keine Verlängerung")

    change_type = models.CharField(
        choices=SubscriptionChangeLogEntryType.choices, null=False, max_length=32
    )
    subscriptions = models.CharField(null=False, blank=False, max_length=1024)
    admin_confirmed = models.DateTimeField(null=True)

    def populate_subscription_changed(
        self,
        actor: TapirUser,
        user: Member,
        change_type: SubscriptionChangeLogEntryType,
        subscriptions: list[Subscription],
        admin_confirmed: datetime.datetime | None,
    ):
        super().populate(actor=actor, user=user)
        self.change_type = change_type
        self.subscriptions = self.build_subscription_list_as_string(subscriptions)
        self.admin_confirmed = admin_confirmed

        return self

    @staticmethod
    def build_subscription_list_as_string(subscriptions: list[Subscription]) -> str:
        subscriptions.sort(key=lambda subscription: subscription.product_id)
        subscriptions_as_string = [
            f"{subscription.quantity} × {subscription.product.name} ({format_date(subscription.start_date)} - {format_date(subscription.end_date)})"
            for subscription in subscriptions
        ]
        return ", ".join(subscriptions_as_string)

    def get_context_data(self):
        context = super().get_context_data()
        context["subscriptions"] = self.subscriptions.split(", ")
        context["change_type"] = self.change_type
        return context


class WaitingListEntry(TapirModel):
    member = models.ForeignKey(Member, on_delete=models.PROTECT, null=True)
    first_name = models.CharField(max_length=256)
    last_name = models.CharField(max_length=256)
    phone_number = PhoneNumberField(_("Telefonnummer"))
    email = models.CharField(max_length=256)
    street = models.CharField(_("Straße und Hausnummer"), max_length=150, blank=True)
    street_2 = models.CharField(_("Adresszusatz"), max_length=150, blank=True)
    postcode = models.CharField(_("Postleitzahl"), max_length=32, blank=True)
    city = models.CharField(_("Ort"), max_length=50, blank=True)
    country = CountryField(_("Land"), blank=True, default="DE")
    pseudonym = models.CharField(_("Pseudonym"), max_length=150, blank=True)
    privacy_consent = models.DateTimeField()
    number_of_coop_shares = models.PositiveSmallIntegerField()
    # if desired_start_date is null, the wish is "as soon as possible"
    desired_start_date = models.DateField(null=True)
    comment = models.TextField(blank=True)
    category = models.CharField(max_length=100, null=True)
    confirmation_link_key = models.UUIDField(null=True)
    link_sent_date = models.DateTimeField(null=True)
    delivery_same_as_billing_address = models.BooleanField(default=True)
    delivery_street = models.CharField(max_length=150, blank=True)
    delivery_street_2 = models.CharField(max_length=150, blank=True)
    delivery_postcode = models.CharField(max_length=32, blank=True)
    delivery_city = models.CharField(max_length=50, blank=True)
    delivery_country = CountryField(blank=True, default="DE")
    delivery_drop_off_location = models.CharField(max_length=255, blank=True)


class WaitingListPickupLocationWish(TapirModel):
    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["waiting_list_entry", "priority"],
                name="unique_waiting_list_priority",
            ),
            UniqueConstraint(
                fields=["waiting_list_entry", "pickup_location"],
                name="unique_waiting_list_location",
            ),
        ]

    waiting_list_entry = models.ForeignKey(
        WaitingListEntry,
        on_delete=models.CASCADE,
        related_name="pickup_location_wishes",
    )
    pickup_location = models.ForeignKey(PickupLocation, on_delete=models.DO_NOTHING)
    priority = models.PositiveSmallIntegerField()


class WaitingListProductWish(TapirModel):
    waiting_list_entry = models.ForeignKey(
        WaitingListEntry, on_delete=models.CASCADE, related_name="product_wishes"
    )
    product = models.ForeignKey(Product, on_delete=models.DO_NOTHING)
    quantity = models.PositiveSmallIntegerField()


class QuestionaireTrafficSourceOption(TapirModel):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class QuestionaireTrafficSourceResponse(TapirModel):
    member = models.ForeignKey(Member, on_delete=models.DO_NOTHING, null=True)
    sources = models.ManyToManyField(QuestionaireTrafficSourceOption)
    timestamp = models.DateTimeField(auto_now_add=True, null=True)


class QuestionaireCancellationReasonResponse(TapirModel):
    member = models.ForeignKey(Member, on_delete=models.DO_NOTHING, null=True)
    reason = models.CharField(max_length=1000)
    custom = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True, null=True)

    def __str__(self):
        return f"{self.member} - {self.reason} - custom:{self.custom} - {format_date(self.timestamp)}"


class ScheduledTask(TapirModel):
    """
    A scheduled task is being executed at the given eta by celery
    """

    STATUS_PENDING = "PENDING"
    STATUS_IN_PROGRESS = "IN_PROGRESS"
    STATUS_DONE = "DONE"
    STATUS_FAILED = "FAILED"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_DONE, "Done"),
        (STATUS_FAILED, "Failed"),
    ]

    task_function = models.CharField(max_length=255)
    task_args = JSONField(blank=True, default=list)
    task_kwargs = JSONField(blank=True, default=dict)
    eta = models.DateTimeField()
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    error_message = models.TextField(blank=True, null=True)

    def execute(self):
        from importlib import import_module

        module_name, function_name = self.task_function.rsplit(".", 1)
        module = import_module(module_name)
        function = getattr(module, function_name)
        try:
            self.status = self.STATUS_IN_PROGRESS
            self.save()
            function(*self.task_args, **self.task_kwargs)
            self.status = self.STATUS_DONE
        except Exception as e:
            self.status = self.STATUS_FAILED
            self.error_message = str(e)
        finally:
            self.save()

    def __str__(self):
        return f"{self.task_function} | eta: {self.eta} | status: {self.status}"


class MemberExtraEmail(TapirModel):
    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["member", "email"],
                name="unique_extra_email",
            ),
            UniqueConstraint(
                fields=["email"],
                condition=Q(confirmed_on__isnull=False),
                name="unique_confirmed_extra_email",
            ),
        ]

    member = models.ForeignKey(Member, on_delete=models.CASCADE)
    email = models.EmailField()
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    confirmed_on = models.DateTimeField(null=True)
    receives_direct_mails = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.member} - Extra-Mail:{self.email}"

    @property
    def is_confirmed(self) -> bool:
        return self.confirmed_on is not None


class MemberExtraEmailCreatedLogEntry(LogEntry):
    template_name = "wirgarten/log/member_extra_email_created_log_entry.html"

    email = models.EmailField(max_length=1024)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)

    def populate_email(
        self, extra_email_object: MemberExtraEmail, actor: TapirUser, user: Member
    ):
        self.populate(actor=actor, user=user)
        self.email = extra_email_object.email
        self.first_name = extra_email_object.first_name
        self.last_name = extra_email_object.last_name

        return self


class MemberExtraEmailUpdatedLogEntry(UpdateModelLogEntry):
    template_name = "wirgarten/log/member_extra_email_updated_log_entry.html"
    excluded_fields = ["updated_at"]


class MemberExtraEmailDeletedLogEntry(LogEntry):
    template_name = "wirgarten/log/member_extra_email_deleted_log_entry.html"

    email = models.EmailField(max_length=1024)

    def populate_email(self, email: str, actor: TapirUser | None, user: Member):
        self.populate(actor=actor, user=user)
        self.email = email

        return self


class MemberExtraEmailSubscriptionsChangedLogEntry(LogEntry):
    template_name = (
        "wirgarten/log/member_extra_email_subscriptions_changed_log_entry.html"
    )

    email = models.EmailField(max_length=1024)
    changes = models.JSONField()

    def populate_changes(self, email: str, changes: list[str], user: Member):
        self.populate(actor=None, user=user)
        self.email = email
        self.changes = changes

        return self


class MemberUnsubscribedFromMailingListsLogEntry(LogEntry):
    template_name = (
        "wirgarten/log/member_unsubscribed_from_mailing_lists_log_entry.html"
    )

    removals = models.JSONField()

    def populate_removals(self, removals: list[str], user: Member):
        self.populate(actor=None, user=user)
        self.removals = removals

        return self


class MemberExtraEmailConfirmedLogEntry(LogEntry):
    template_name = "wirgarten/log/member_extra_email_confirmed_log_entry.html"

    email = models.EmailField(max_length=1024)

    def populate_email(self, email: str, actor: TapirUser | None, user: Member):
        self.populate(actor=actor, user=user)
        self.email = email

        return self


class OrderFeedback(TapirModel):
    member = models.ForeignKey(
        "Member", on_delete=models.CASCADE, null=True, blank=True
    )
    waiting_list_entry = models.ForeignKey(
        "WaitingListEntry", on_delete=models.CASCADE, null=True, blank=True
    )
    bidding_round = models.ForeignKey(
        "bidding_round.BiddingRound",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    feedback_text = models.TextField()

    def clean(self):
        super().clean()
        if not self.member and not self.waiting_list_entry:
            raise ValidationError(
                "OrderFeedback must have either a member or a waiting_list_entry."
            )
