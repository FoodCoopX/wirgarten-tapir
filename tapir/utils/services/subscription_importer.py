import datetime

from django.db.models import F

from tapir.accounts.services.email_normaliser import EmailNormaliser
from tapir.bakery.services.breaddelivery_service import BreadDeliveryService
from tapir.payments.services.mandate_reference_provider import MandateReferenceProvider
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.subscriptions.services.notice_period_manager import NoticePeriodManager
from tapir.utils.config import (
    MEMBER_IMPORT_STATUS_SKIPPED,
    MEMBER_IMPORT_STATUS_CREATED,
    MEMBER_IMPORT_STATUS_UPDATED,
)
from tapir.utils.exceptions import TapirDataImportException
from tapir.log.util import freeze_for_log
from tapir.utils.models import (
    SubscriptionImportedLogEntry,
    SubscriptionImportUpdatedLogEntry,
)
from tapir.utils.services.data_import_utils import DataImportUtils
from tapir.wirgarten.constants import NO_DELIVERY
from tapir.wirgarten.models import Member, GrowingPeriod, Product, Subscription
from tapir.wirgarten.utils import get_today, get_now


class SubscriptionImporter:
    @classmethod
    def import_subscription(cls, row: dict[str, str], update_existing: bool):
        # VertragNr,Zeitstempel,E-Mail-Adresse,Tapir-ID,Mitgliedernummer,Probevertrag,Vertragsbeginn,[S-Ernteanteil],[M-Ernteanteil],[L-Ernteanteil],[XL-Ernteanteil],product,Quantity,"Gesamtzahlung",Vertragsgrundsätze,Abholort,Email-Adressen,Ernteanteilsreduzierung/erhöhung,consent_widerruf,consent_vertragsgrundsätze,cancellation.ts

        member_no = DataImportUtils.parse_member_number(
            value=row.get("Mitgliedernummer"), cache={}
        )
        email = DataImportUtils.normalize_cell(row.get("Email"))
        email = EmailNormaliser.normalise(email)
        member = cls.get_member_by_number_or_email(member_no=member_no, email=email)

        start_date = DataImportUtils.to_date(row.get("Vertragsbeginn"))
        if not start_date:
            raise TapirDataImportException(
                f"No start_date (Vertragsbeginn) found, cell value: {row.get('Vertragsbeginn')}"
            )

        growing_period = GrowingPeriod.objects.filter(
            start_date__lte=start_date, end_date__gte=start_date
        ).first()

        if not growing_period:
            raise TapirDataImportException(
                f"No growing period (=Vertragsperiode) found that contains the given contract start date ({start_date}) for member number {member_no}"
            )

        mandate_ref = MandateReferenceProvider.get_or_create_mandate_reference(
            member, cache={}
        )

        product_name = DataImportUtils.normalize_cell(row.get("product"))
        product_type_name = DataImportUtils.normalize_cell(row.get("product_type"))
        product = cls.get_product_by_name(
            product_name=product_name, product_type_name=product_type_name
        )

        if product.type.delivery_cycle != NO_DELIVERY[0] and (
            MemberPickupLocationGetter.get_member_pickup_location_id(
                member=member, reference_date=max(start_date, get_today())
            )
            is None
        ):
            raise TapirDataImportException(
                f"Member {member} should get a subscription for {product} but they don't have a pickup location"
            )

        trial_period_is_enabled = DataImportUtils.safe_bool(row.get("Probezeit"))
        trial_end_date_override = DataImportUtils.to_date(
            row.get("Ende Probezeit (Sonntag)")
        )

        quantity = DataImportUtils.safe_int(row.get("Quantity"))
        start_date = DataImportUtils.to_date(row.get("Vertragsbeginn"))
        end_date = DataImportUtils.to_date(row.get("Vertragsende"))
        if end_date is None:
            # we must explicitly check for end date because the end_date field accepts None and
            # DataImportUtils.to_date can return None if for example the column doesn't exist.
            raise TapirDataImportException("Missing end date")
        consent_ts = DataImportUtils.to_datetime(row.get("consent_vertragsgrundsätze"))
        withdrawal_consent_ts = DataImportUtils.to_datetime(row.get("consent_widerruf"))
        price_override = DataImportUtils.safe_float(
            row.get("Personalisierter Betrag", None), default=None
        )

        subscription = Subscription.objects.filter(
            member=member, product=product, start_date=start_date
        ).first()
        cancellation_ts = cls.get_cancellation_ts(
            cancellation_cell=row.get("cancellation.ts"),
            end_date=end_date,
            growing_period=growing_period,
            existing_subscription=subscription,
        )

        if subscription:
            if not update_existing:
                return MEMBER_IMPORT_STATUS_SKIPPED

            import_status = cls.updated_existing_subscription(
                cancellation_ts=cancellation_ts,
                consent_ts=consent_ts,
                end_date=end_date,
                existing_subscription=subscription,
                quantity=quantity,
                trial_end_date_override=trial_end_date_override,
                trial_period_is_enabled=trial_period_is_enabled,
                withdrawal_consent_ts=withdrawal_consent_ts,
                price_override=price_override,
            )
        else:
            subscription = Subscription.objects.create(
                member=member,
                quantity=quantity,
                start_date=start_date,
                end_date=end_date,
                cancellation_ts=cancellation_ts,
                mandate_ref=mandate_ref,
                period=growing_period,
                product=product,
                consent_ts=consent_ts,
                withdrawal_consent_ts=withdrawal_consent_ts,
                trial_disabled=(
                    not trial_period_is_enabled
                    if trial_period_is_enabled is not None
                    else False
                ),
                trial_end_date_override=trial_end_date_override,
                notice_period_duration=NoticePeriodManager.get_notice_period_duration(
                    product_type=product.type,
                    growing_period=growing_period,
                    cache={},
                ),
                notice_period_unit=NoticePeriodManager.get_notice_period_unit(
                    product_type=product.type,
                    growing_period=growing_period,
                    cache={},
                ),
                price_override=price_override,
            )
            Subscription.objects.filter(id=subscription.id).update(
                created_at=F("start_date")
            )
            SubscriptionImportedLogEntry().populate(
                model=subscription, actor=None, user=member
            ).save()
            import_status = MEMBER_IMPORT_STATUS_CREATED

        cls.update_trial_period_for_solidarity_contributions(member, subscription)
        BreadDeliveryService.ensure_bread_deliveries_for_member(member)
        return import_status

    @staticmethod
    def get_cancellation_ts(
        cancellation_cell: str | None,
        end_date: datetime.date,
        growing_period: GrowingPeriod,
        existing_subscription: Subscription | None,
    ) -> datetime.datetime | None:
        cancellation_ts = DataImportUtils.to_datetime(cancellation_cell)
        if cancellation_ts is not None:
            return cancellation_ts

        if end_date >= growing_period.end_date:
            return None

        if existing_subscription and existing_subscription.cancellation_ts:
            return existing_subscription.cancellation_ts

        return get_now()

    @classmethod
    def updated_existing_subscription(
        cls,
        cancellation_ts: datetime.datetime | None,
        consent_ts: datetime.datetime | None,
        end_date: datetime.date | None,
        existing_subscription: Subscription,
        quantity: int,
        trial_end_date_override: datetime.date | None,
        trial_period_is_enabled: bool | None,
        withdrawal_consent_ts: datetime.datetime | None,
        price_override: float | None,
    ) -> str:
        is_updated = False
        subscription_before = freeze_for_log(existing_subscription)

        map_from_attribute_to_value = {
            "quantity": quantity,
            "end_date": end_date,
            "cancellation_ts": cancellation_ts,
            "consent_ts": consent_ts,
            "withdrawal_consent_ts": withdrawal_consent_ts,
            "trial_end_date_override": trial_end_date_override,
            "price_override": price_override,
        }

        for attribute, value in map_from_attribute_to_value.items():
            if DataImportUtils.update_if_diff(existing_subscription, attribute, value):
                is_updated = True

        if trial_period_is_enabled is not None and DataImportUtils.update_if_diff(
            existing_subscription,
            "trial_disabled",
            not trial_period_is_enabled,
        ):
            is_updated = True

        if not is_updated:
            return MEMBER_IMPORT_STATUS_SKIPPED

        try:
            existing_subscription.save()
        except Exception as e:
            raise TapirDataImportException(f"Error updating subscription: {e}")

        SubscriptionImportUpdatedLogEntry().populate(
            old_frozen=subscription_before,
            new_model=existing_subscription,
            actor=None,
            user=existing_subscription.member,
        ).save()
        return MEMBER_IMPORT_STATUS_UPDATED

    @staticmethod
    def get_member_by_number_or_email(member_no: int | None, email: str):
        if member_no is not None:
            member = Member.objects.filter(member_no=member_no).first()
            if member:
                return member

        if email != "":
            member = Member.objects.filter(email=email).first()
            if member:
                return member

        raise TapirDataImportException(
            f"Could not find member with number '{member_no}' or email '{email}'"
        )

    @staticmethod
    def get_product_by_name(product_name: str, product_type_name: str):
        if not product_type_name:
            products = Product.objects.filter(name=product_name)
            if products.count() > 1:
                raise TapirDataImportException(
                    f"Multiple product exist with the name '{product_name}', you must specify the product type name too (column product_type)"
                )
            if products.count() == 0:
                raise TapirDataImportException(
                    f"No product found with the name '{product_name}' (product type name not specified)"
                )
            return products.get()

        return Product.objects.get(name=product_name, type__name=product_type_name)

    @classmethod
    def update_trial_period_for_solidarity_contributions(
        cls, member: Member, subscription: Subscription
    ):
        contributions = SolidarityContribution.objects.filter(member=member)
        if not contributions.exists():
            return

        if subscription.trial_disabled:
            contributions.update(trial_disabled=True)

        if subscription.trial_end_date_override:
            contributions.update(
                trial_end_date_override=subscription.trial_end_date_override
            )
