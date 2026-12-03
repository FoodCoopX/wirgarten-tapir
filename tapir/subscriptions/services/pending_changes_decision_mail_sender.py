from dataclasses import dataclass, field

from tapir.coop.services.token_builder_coop_entry import TokenBuilderCoopEntry
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.models import Subscription, CoopShareTransaction
from tapir.wirgarten.utils import format_subscription_list_html


@dataclass
class MemberOrderMailData:
    subscriptions: list[Subscription] = field(default_factory=list)
    number_of_coop_shares: int = 0
    solidarity_contributions: list[SolidarityContribution] = field(default_factory=list)


class PendingChangesDecisionMailSender:
    @classmethod
    def send_confirmation_mails(
        cls,
        subscriptions: list[Subscription],
        share_transactions: list[CoopShareTransaction],
        solidarity_contributions: list[SolidarityContribution],
    ):
        cls._send_mails(
            event_key=Events.ORDER_CONFIRMED_BY_ADMIN,
            subscriptions=subscriptions,
            share_transactions=share_transactions,
            solidarity_contributions=solidarity_contributions,
        )

    @classmethod
    def send_revocation_mails(
        cls,
        subscriptions: list[Subscription],
        share_transactions: list[CoopShareTransaction],
        solidarity_contributions: list[SolidarityContribution],
    ):
        cls._send_mails(
            event_key=Events.ORDER_REVOKED,
            subscriptions=subscriptions,
            share_transactions=share_transactions,
            solidarity_contributions=solidarity_contributions,
        )

    @classmethod
    def _send_mails(
        cls,
        event_key: str,
        subscriptions: list[Subscription],
        share_transactions: list[CoopShareTransaction],
        solidarity_contributions: list[SolidarityContribution],
    ):
        data_by_member_id = cls._group_by_member_id(
            subscriptions=subscriptions,
            share_transactions=share_transactions,
            solidarity_contributions=solidarity_contributions,
        )

        for member_id, data in data_by_member_id.items():
            earliest_contribution = min(
                data.solidarity_contributions,
                key=lambda contribution: contribution.start_date,
                default=None,
            )
            TransactionalTrigger.fire_action(
                trigger_data=TransactionalTriggerData(
                    key=event_key,
                    recipient_id_in_base_queryset=member_id,
                    token_data={
                        "contract_list": format_subscription_list_html(
                            data.subscriptions
                        ),
                        "number_of_coop_shares": data.number_of_coop_shares,
                    }
                    | TokenBuilderCoopEntry.build_mail_tokens_for_solidarity_contribution(
                        earliest_contribution
                    ),
                ),
            )

    @staticmethod
    def _group_by_member_id(
        subscriptions: list[Subscription],
        share_transactions: list[CoopShareTransaction],
        solidarity_contributions: list[SolidarityContribution],
    ) -> dict[str, MemberOrderMailData]:
        data_by_member_id: dict[str, MemberOrderMailData] = {}

        for subscription in subscriptions:
            data = data_by_member_id.setdefault(
                subscription.member_id, MemberOrderMailData()
            )
            data.subscriptions.append(subscription)

        for share_transaction in share_transactions:
            data = data_by_member_id.setdefault(
                share_transaction.member_id, MemberOrderMailData()
            )
            data.number_of_coop_shares += share_transaction.quantity

        for contribution in solidarity_contributions:
            data = data_by_member_id.setdefault(
                contribution.member_id, MemberOrderMailData()
            )
            data.solidarity_contributions.append(contribution)

        return data_by_member_id

    @classmethod
    def send_confirmation_mail_if_necessary(
        cls,
        confirm_creation_ids: list[str],
        confirm_purchase_ids: list[str],
    ):
        if len(confirm_creation_ids) == 0 and len(confirm_purchase_ids) == 0:
            return

        data_by_member = cls.build_data_by_member(
            confirm_creation_ids, confirm_purchase_ids, skip_auto_confirmed=True
        )

        for member, data in data_by_member.items():
            TransactionalTrigger.fire_action(
                TransactionalTriggerData(
                    key=Events.ORDER_CONFIRMED_BY_ADMIN,
                    recipient_id_in_base_queryset=member.id,
                    token_data={
                        "contract_list": format_subscription_list_html(
                            data["subscriptions"]
                        ),
                        "number_of_coop_shares": data["number_of_coop_shares"],
                    },
                ),
            )

    @classmethod
    def build_data_by_member(
        cls,
        confirm_creation_ids: list[str],
        confirm_purchase_ids: list[str],
        skip_auto_confirmed: bool,
    ):
        data_by_member = {}

        for subscription in Subscription.objects.filter(
            id__in=confirm_creation_ids
        ).select_related("member", "product__type"):
            if skip_auto_confirmed and subscription.auto_confirmed is not None:
                continue
            if subscription.member not in data_by_member:
                data_by_member[subscription.member] = {
                    "subscriptions": [],
                    "number_of_coop_shares": 0,
                }
            data_by_member[subscription.member]["subscriptions"].append(subscription)

        for share_transaction in CoopShareTransaction.objects.filter(
            id__in=confirm_purchase_ids
        ).select_related("member"):
            if skip_auto_confirmed and share_transaction.auto_confirmed is not None:
                continue
            if share_transaction.member not in data_by_member:
                data_by_member[share_transaction.member] = {
                    "subscriptions": [],
                    "number_of_coop_shares": 0,
                }

            data_by_member[share_transaction.member][
                "number_of_coop_shares"
            ] += share_transaction.quantity

        return data_by_member
