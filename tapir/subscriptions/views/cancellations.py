import datetime

from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, OpenApiParameter
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)

from tapir.accounts.models import TapirUser
from tapir.associations.services.association_membership_cancellation_manager import (
    AssociationMembershipCancellationManager,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.coop_membership_cancellation_manager import (
    CoopMembershipCancellationManager,
)
from tapir.deliveries.services.get_deliveries_service import GetDeliveriesService
from tapir.solidarity_contribution.services.member_solidarity_contribution_service import (
    MemberSolidarityContributionService,
)
from tapir.subscriptions.serializers import (
    CancellationDataSerializer,
    CancelSubscriptionsViewResponseSerializer,
    CancelSubscriptionsRequestSerializer,
)
from tapir.subscriptions.services.product_cancellation_data_builder import (
    ProductCancellationDataBuilder,
)
from tapir.subscriptions.services.subscribed_products_service import (
    SubscribedProductsService,
)
from tapir.subscriptions.services.subscription_cancellation_manager import (
    SubscriptionCancellationManager,
)
from tapir.subscriptions.services.subscription_delivered_in_week_checked import (
    SubscriptionDeliveredInWeekChecker,
)
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.constants import WEEKLY, NO_DELIVERY
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.models import (
    Member,
    Product,
    SubscriptionChangeLogEntry,
    QuestionaireCancellationReasonResponse,
    ProductType,
    Subscription,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.products import (
    get_active_and_future_subscriptions,
)
from tapir.wirgarten.utils import (
    check_permission_or_self,
    format_date,
    format_subscription_list_html,
    get_now,
    get_today,
    legal_status_is_cooperative,
)


class GetCancellationDataView(APIView):
    @extend_schema(
        responses={200: CancellationDataSerializer()},
        parameters=[
            OpenApiParameter(name="member_id", type=str),
        ],
    )
    def get(self, request):
        member = get_object_or_404(Member, id=request.query_params.get("member_id"))
        check_permission_or_self(member.id, request)

        cache = {}
        data = {
            "can_cancel_coop_membership": legal_status_is_cooperative(cache=cache)
            and CoopMembershipCancellationManager.can_member_cancel_coop_membership(
                member=member, reference_date=get_today(cache), cache=cache
            ),
            "can_cancel_association_membership": AssociationMembershipCancellationManager.can_member_cancel_association_membership(
                member=member, cache=cache
            ),
            "subscribed_products": ProductCancellationDataBuilder.build_data_for_all_products(
                member=member, cache=cache
            ),
            "legal_status": get_parameter_value(
                key=ParameterKeys.ORGANISATION_LEGAL_STATUS, cache=cache
            ),
            "default_cancellation_reasons": [
                reason.strip()
                for reason in get_parameter_value(
                    ParameterKeys.MEMBER_CANCELLATION_REASON_CHOICES, cache=cache
                ).split(";")
            ],
            "solidarity_contribution_data": self.build_solidarity_contribution_data(
                member=member, cache=cache
            ),
            "show_trial_period_help_text": self.show_trial_period_help_text(
                cache=cache, member=member
            ),
            "trial_period_duration": get_parameter_value(
                key=ParameterKeys.TRIAL_PERIOD_DURATION, cache=cache
            ),
            "trial_period_is_flexible": get_parameter_value(
                key=ParameterKeys.TRIAL_PERIOD_CAN_BE_CANCELLED_BEFORE_END, cache=cache
            ),
            "contact_email": get_parameter_value(
                key=ParameterKeys.SITE_EMAIL, cache=cache
            ),
        }

        return Response(
            CancellationDataSerializer(data).data,
            status=status.HTTP_200_OK,
        )

    @classmethod
    def show_trial_period_help_text(cls, cache: dict, member: Member):
        if not get_parameter_value(ParameterKeys.TRIAL_PERIOD_ENABLED, cache=cache):
            return False

        relevant_product_types = ProductType.objects.exclude(
            delivery_cycle__in=[WEEKLY[0], NO_DELIVERY[0]]
        )

        return (
            get_active_and_future_subscriptions(cache=cache)
            .filter(member=member, product__type__in=relevant_product_types)
            .exists()
        )

    @classmethod
    def build_solidarity_contribution_data(cls, member: Member, cache: dict):
        contributions = SubscriptionCancellationManager.get_solidarity_contributions_that_could_be_cancelled(
            member=member, cache=cache
        )
        today = get_today(cache=cache)

        if not contributions.exists():
            return {
                "exists": False,
                "is_in_trial": False,
                "is_negative": False,
                "cancellation_date": today,
            }

        return {
            "exists": True,
            "is_in_trial": any(
                TrialPeriodManager.is_contract_in_trial(
                    contract=contribution, reference_date=today, cache=cache
                )
                for contribution in contributions
            ),
            "is_negative": contributions.filter(amount__lt=0).exists(),
            "cancellation_date": SubscriptionCancellationManager.get_earliest_possible_cancellation_date_for_solidarity_contribution(
                member=member, cache=cache
            ),
        }


class CancelSubscriptionsView(APIView):
    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: CancelSubscriptionsViewResponseSerializer()},
        request=CancelSubscriptionsRequestSerializer,
    )
    def post(self, request):
        serializer = CancelSubscriptionsRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        member = get_object_or_404(Member, id=serializer.validated_data["member_id"])
        check_permission_or_self(member.id, request)

        product_ids = serializer.validated_data.get("product_ids", [])
        products_selected_for_cancellation = {
            get_object_or_404(Product, id=product_id)
            for product_id in product_ids
            if product_id != ""
        }

        cancel_coop_membership = serializer.validated_data["cancel_coop_membership"]
        cancel_association_membership = serializer.validated_data[
            "cancel_association_membership"
        ]
        cancellation_reasons = serializer.validated_data.get("cancellation_reasons", [])
        custom_cancellation_reason = serializer.validated_data.get(
            "custom_cancellation_reason", None
        )
        cancel_solidarity_contribution = serializer.validated_data.get(
            "cancel_solidarity_contribution", []
        )

        try:
            self.validate_everything(
                cancel_coop_membership=cancel_coop_membership,
                cancel_association_membership=cancel_association_membership,
                member=member,
                products_selected_for_cancellation=products_selected_for_cancellation,
                cancellation_reasons=cancellation_reasons,
                custom_cancellation_reason=custom_cancellation_reason,
                cancel_solidarity_contribution=cancel_solidarity_contribution,
            )
        except ValidationError as e:
            return self.build_response(
                subscriptions_cancelled=False, errors=[e.message]
            )

        self.apply_changes(
            cancel_coop_membership=cancel_coop_membership,
            cancel_association_membership=cancel_association_membership,
            member=member,
            products_selected_for_cancellation=products_selected_for_cancellation,
            actor=request.user,
            cancellation_reasons=cancellation_reasons,
            custom_cancellation_reason=custom_cancellation_reason,
            cancel_solidarity_contribution=cancel_solidarity_contribution,
        )

        return self.build_response(subscriptions_cancelled=True, errors=[])

    @transaction.atomic
    def apply_changes(
        self,
        cancel_coop_membership: bool,
        cancel_association_membership: bool,
        member: Member,
        products_selected_for_cancellation: set[Product],
        actor: TapirUser,
        cancellation_reasons: list[str],
        custom_cancellation_reason: str | None,
        cancel_solidarity_contribution: bool,
    ):
        is_trial_cancellation = any(
            TrialPeriodManager.is_product_in_trial(
                product=product, member=member, cache=self.cache
            )
            for product in products_selected_for_cancellation
        )

        all_cancelled_subscriptions = []
        all_deleted_subscriptions = []
        for product in products_selected_for_cancellation:
            cancelled_subscriptions, deleted_subscriptions = (
                SubscriptionCancellationManager.cancel_subscriptions(
                    product, member, cache=self.cache
                )
            )
            all_cancelled_subscriptions.extend(cancelled_subscriptions)
            all_deleted_subscriptions.extend(deleted_subscriptions)

        all_relevant_subscriptions = (
            all_cancelled_subscriptions + all_deleted_subscriptions
        )
        if len(all_relevant_subscriptions) > 0:
            self._send_cancellation_mail(
                member=member,
                cancelled_subscriptions=all_relevant_subscriptions,
                is_trial_cancellation=is_trial_cancellation,
            )

        if cancel_solidarity_contribution:
            MemberSolidarityContributionService.assign_contribution_to_member(
                member=member,
                change_date=SubscriptionCancellationManager.get_earliest_possible_cancellation_date_for_solidarity_contribution(
                    member=member, cache=self.cache
                ),
                amount=0,
                admin_confirmed=None,
                actor=actor,
                cache=self.cache,
            )

        if len(all_cancelled_subscriptions) > 0:
            SubscriptionChangeLogEntry().populate_subscription_changed(
                actor=actor,
                user=member,
                change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
                subscriptions=all_cancelled_subscriptions,
                admin_confirmed=get_now(cache=self.cache),
            ).save()

        if len(all_deleted_subscriptions) > 0:
            SubscriptionChangeLogEntry().populate_subscription_changed(
                actor=actor,
                user=member,
                change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
                subscriptions=all_deleted_subscriptions,
                admin_confirmed=None,
            ).save()

        if cancel_coop_membership:
            CoopMembershipCancellationManager.cancel_coop_membership(
                member, cache=self.cache, actor=actor
            )

        if cancel_association_membership:
            end_date = AssociationMembershipCancellationManager.get_earliest_possible_membership_cancellation_date(
                member=member, cache=self.cache
            )
            AssociationMembershipCancellationManager.cancel_association_membership(
                member=member, end_date=end_date, actor=actor, cache=self.cache
            )

        for reason in cancellation_reasons:
            QuestionaireCancellationReasonResponse.objects.create(
                member=member, reason=reason, custom=False
            )
        if custom_cancellation_reason is not None:
            QuestionaireCancellationReasonResponse.objects.create(
                member=member,
                reason=custom_cancellation_reason,
                custom=True,
            )

    def _send_cancellation_mail(
        self,
        member: Member,
        cancelled_subscriptions: list[Subscription],
        is_trial_cancellation: bool,
    ):
        contract_end_date = max(
            subscription.end_date for subscription in cancelled_subscriptions
        )
        token_data = {
            "contract_list": format_subscription_list_html(
                sorted(
                    cancelled_subscriptions,
                    key=lambda subscription: subscription.end_date,
                )
            ),
            "contract_end_date": format_date(contract_end_date),
            "last_pickup_date": self._build_last_pickup_date(
                member=member, contract_end_date=contract_end_date
            ),
        }

        TransactionalTrigger.fire_action(
            TransactionalTriggerData(
                key=(
                    Events.TRIAL_CANCELLATION
                    if is_trial_cancellation
                    else Events.CONTRACT_CANCELLED
                ),
                recipient_id_in_base_queryset=member.id,
                token_data=token_data,
            ),
        )

    def _build_last_pickup_date(
        self, member: Member, contract_end_date: datetime.date
    ) -> str:
        deliveries = GetDeliveriesService.get_deliveries(
            member=member,
            date_from=get_today(cache=self.cache),
            date_to=contract_end_date,
            cache=self.cache,
        )
        pickups = [
            delivery for delivery in deliveries if self._is_actual_pickup(delivery)
        ]
        if len(pickups) == 0:
            return "Letzte Abholung schon vergangen"
        return format_date(pickups[-1]["delivery_date"])

    def _is_actual_pickup(self, delivery: dict) -> bool:
        return any(
            SubscriptionDeliveredInWeekChecker.is_subscription_delivered_in_week(
                subscription=subscription,
                delivery_date=delivery["delivery_date"],
                cache=self.cache,
                skip_donation_check=False,
            )
            for subscription in delivery["subscriptions"]
        )

    def validate_everything(
        self,
        cancel_coop_membership: bool,
        cancel_association_membership: bool,
        member: Member,
        products_selected_for_cancellation: set[Product],
        cancellation_reasons: list[str],
        custom_cancellation_reason: str | None,
        cancel_solidarity_contribution: bool,
    ):
        subscribed_products = SubscribedProductsService.get_subscribed_products(
            member=member, cache=self.cache
        )

        if cancel_coop_membership:
            self.validate_coop_membership_cancellation(
                member=member,
                products_selected_for_cancellation=products_selected_for_cancellation,
                subscribed_products=subscribed_products,
            )

        if cancel_association_membership:
            self.validate_association_membership_cancellation(
                member=member,
                products_selected_for_cancellation=products_selected_for_cancellation,
                subscribed_products=subscribed_products,
            )

        if (
            any(
                product_type.must_be_subscribed_to
                for product_type in TapirCache.get_all_product_types(cache=self.cache)
            )
            and self.is_at_least_one_optional_product_not_selected(
                subscribed_products,
                products_selected_for_cancellation,
            )
            and self.are_all_required_products_selected(
                subscribed_products,
                products_selected_for_cancellation,
            )
        ):
            raise ValidationError(
                "Du kannst keine Zusatzabos beziehen, wenn du das Basis-Abo kündigst."
            )

        valid_cancellation_reasons = get_parameter_value(
            ParameterKeys.MEMBER_CANCELLATION_REASON_CHOICES, cache=self.cache
        ).split(";")
        valid_cancellation_reasons = [
            reason.strip() for reason in valid_cancellation_reasons
        ]
        for reason in cancellation_reasons:
            if reason not in valid_cancellation_reasons:
                raise ValidationError(
                    f"Folgender Kündigungsgrund ist nicht gültig: {reason}, gültige Gründe sind: {valid_cancellation_reasons}"
                )

        if len(cancellation_reasons) == 0 and custom_cancellation_reason is None:
            raise ValidationError(
                "Es muss mindestens 1 Kündigungsgrund angegeben werden."
            )

        if cancel_solidarity_contribution:
            contributions = SubscriptionCancellationManager.get_solidarity_contributions_that_could_be_cancelled(
                member=member, cache=self.cache
            )
            if not contributions.exists():
                raise ValidationError("Es kann kein Solidarbeitrag gekündigt werden.")

        if (
            not cancel_solidarity_contribution
            and SubscriptionCancellationManager.negative_solidarity_contribution_must_be_cancelled(
                member=member,
                products_selected_for_cancellation=products_selected_for_cancellation,
                cancel_association_membership=cancel_association_membership,
                cache=self.cache,
            )
        ):
            raise ValidationError(
                "Der negative Solidarbeitrag muss gekündigt werden, wenn alle Verträge gekündigt werden."
            )

    def validate_coop_membership_cancellation(
        self,
        member: Member,
        products_selected_for_cancellation: set[Product],
        subscribed_products: set[Product],
    ):
        if not CoopMembershipCancellationManager.can_member_cancel_coop_membership(
            member=member, reference_date=get_today(cache=self.cache), cache=self.cache
        ):
            raise ValidationError(
                "Es ist nur möglich, die Beitrittserklärung zu widerrufen, wenn du noch nicht Mitglied bist."
            )

        if products_selected_for_cancellation != subscribed_products:
            raise ValidationError(
                "Es ist nur möglich, die Beitrittserklärung zu widerrufen, wenn du auch alle Verträge kündigst."
            )

    def validate_association_membership_cancellation(
        self,
        member: Member,
        products_selected_for_cancellation: set[Product],
        subscribed_products: set[Product],
    ):
        if not AssociationMembershipCancellationManager.does_member_have_a_cancellable_membership(
            member=member, reference_date=get_today(self.cache), cache=self.cache
        ):
            raise ValidationError(
                "Es gibt keine Vereinsmitgliedschaft, die beendet werden kann."
            )

        if products_selected_for_cancellation != subscribed_products:
            raise ValidationError(
                "Es ist nur möglich, die Vereinsmitgliedschaft zu beenden, wenn du auch alle Verträge kündigst."
            )

    @staticmethod
    def are_all_required_products_selected(
        subscribed_products: set[Product],
        products_selected_for_cancellation: set[Product],
    ):
        for product in subscribed_products:
            if (
                product.type.must_be_subscribed_to
                and product not in products_selected_for_cancellation
            ):
                return False
        return True

    @staticmethod
    def is_at_least_one_optional_product_not_selected(
        subscribed_products: set[Product],
        products_selected_for_cancellation: set[Product],
    ):
        for product in subscribed_products:
            if (
                product not in products_selected_for_cancellation
                and not product.type.must_be_subscribed_to
            ):
                return True

        return False

    @staticmethod
    def build_response(subscriptions_cancelled: bool, errors: list[str]):
        return Response(
            CancelSubscriptionsViewResponseSerializer(
                {"subscriptions_cancelled": subscriptions_cancelled, "errors": errors}
            ).data,
            status=status.HTTP_200_OK,
        )
