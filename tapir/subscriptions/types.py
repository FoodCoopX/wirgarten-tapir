import datetime
from dataclasses import dataclass
from decimal import Decimal

from tapir.core.types import SelectOption
from tapir.subscriptions.services.admin_subscription_change_member_data_builder import (
    MemberSummary,
)
from tapir.wirgarten.models import Member, Product, Subscription

type TapirOrder = dict[Product, int]


@dataclass(frozen=True)
class SubscriptionPrerequisitesInput:
    desired_pickup_location_id: str | None
    iban: str
    account_owner: str
    sepa_mandate_confirmed: bool


@dataclass(frozen=True)
class AdminSizeChange:
    member: Member
    subscription: Subscription
    new_product: Product
    change_date: datetime.date
    order: TapirOrder
    prerequisites: SubscriptionPrerequisitesInput


@dataclass(frozen=True)
class AdminSubscriptionAddition:
    member: Member
    product: Product
    quantity: int
    start_date: datetime.date
    prerequisites: SubscriptionPrerequisitesInput


@dataclass(frozen=True)
class DateOption:
    date: datetime.date | None
    enabled: bool


@dataclass(frozen=True)
class WeekOption:
    date: datetime.date
    is_before_next_possible_start: bool
    has_no_delivery: bool


@dataclass(frozen=True)
class StartDateOptions:
    next_possible_start: DateOption
    weeks: list[WeekOption]
    next_period_start: DateOption


@dataclass(frozen=True)
class SubscriptionListRow:
    id: str
    member_id: str
    member_number: str | None
    member_name: str
    member_email: str
    created_at: datetime.datetime
    start_date: datetime.date
    end_date: datetime.date
    cancelled_at: datetime.datetime | None
    trial_end_date: datetime.date | None
    trial_disabled: bool
    product_type_name: str
    product_name: str
    quantity: int
    monthly_price: Decimal
    price_overridden: bool
    pickup_location_name: str | None


@dataclass(frozen=True)
class SubscriptionListPage:
    count: int
    quantity_sum: int
    filtered_member: MemberSummary | None
    results: list[SubscriptionListRow]


@dataclass(frozen=True)
class ProductSelectOption:
    id: str
    label: str
    product_type_id: str


@dataclass(frozen=True)
class SubscriptionListConfig:
    default_period_id: str | None
    periods: list[SelectOption]
    pickup_locations: list[SelectOption]
    product_types: list[SelectOption]
    products: list[ProductSelectOption]
    membership_types: list[SelectOption]
    price_modes: list[SelectOption]
    trial_period_enabled: bool


@dataclass(frozen=True)
class TrialPeriodNoticeEntry:
    label: str
    trial_end_date: datetime.date
