import datetime
from dataclasses import dataclass
from decimal import Decimal

from tapir.core.filters.member_list_filter import ContractStatusFilterState


@dataclass(frozen=True)
class SelectOption:
    id: str
    label: str


@dataclass(frozen=True)
class MemberListRow:
    id: str
    member_number: str | None
    first_name: str
    last_name: str
    email: str
    email_verified: bool
    phone_number: str | None
    coop_shares_total_value: Decimal | None
    deposit_agreed: Decimal | None
    deposit_exported: Decimal | None
    deposit_agreement_requested: bool | None
    monthly_payment: float
    current_contribution: Decimal | None
    future_contribution_amount: Decimal | None
    future_contribution_start_date: datetime.date | None
    pickup_location_name: str | None
    has_pickup_location_without_subscription: bool
    entry_date: datetime.date | None
    exit_date: datetime.date | None


@dataclass(frozen=True)
class MemberListPage:
    count: int
    results: list[MemberListRow]


@dataclass(frozen=True)
class MemberListConfig:
    is_cooperative: bool
    is_association: bool
    show_deposits: bool
    delivery_charge_enabled: bool
    pickup_locations: list[SelectOption]
    membership_types: list[SelectOption]
    deposit_statuses: list[SelectOption]
    contract_status_filter_state: ContractStatusFilterState
    contract_statuses: list[SelectOption]
