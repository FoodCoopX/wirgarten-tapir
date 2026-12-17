import datetime

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.db.models import F, Sum
from django.utils.translation import gettext
from django.views import generic
from tapir.mail.models import MailCategory

from tapir.accounts.models import EmailChangeRequest
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.services.bidding_round_view_service import (
    BiddingRoundViewService,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.coop_membership_cancellation_manager import (
    CoopMembershipCancellationManager,
)
from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.coop.services.membership_text_service import MembershipTextService
from tapir.deliveries.config import DELIVERY_DONATION_MODE_DISABLED
from tapir.deliveries.services.joker_wording_service import JokerWordingService
from tapir.payments.models import MemberPaymentRhythm
from tapir.pickup_locations.services.home_delivery_address_validator import (
    HomeDeliveryAddressValidator,
)
from tapir.pickup_locations.services.member_delivery_address_getter import (
    MemberDeliveryAddressGetter,
)
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.payments.services.payment_export_exclusion_period_service import (
    PaymentExportExclusionPeriodService,
)
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.subscriptions.services.subscription_price_calculator import (
    SubscriptionPriceCalculator,
)
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import (
    CoopShareTransaction,
    GrowingPeriod,
    Member,
    Subscription,
    WaitingListEntry,
    ProductType,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.payment import (
    get_active_subscriptions_grouped_by_product_type,
)
from tapir.wirgarten.service.products import (
    get_active_product_types,
    get_active_subscriptions,
    get_available_product_types,
    get_active_and_future_subscriptions,
)
from tapir.wirgarten.utils import (
    format_date,
    get_today,
    legal_status_is_association,
    legal_status_is_cooperative,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.user_utils import UserUtils
from tapir.wirgarten.views.mixin import PermissionOrSelfRequiredMixin


class MemberDetailView(PermissionOrSelfRequiredMixin, generic.DetailView):
    model = Member
    template_name = "wirgarten/member/member_detail.html"
    permission_required = Permission.Accounts.VIEW

    def get_user_pk(self):
        return self.kwargs["pk"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        cache = {}
        today = kwargs.get("start_date", get_today(cache=cache))
        next_month = today + relativedelta(months=1, day=1)

        context["object"] = self.object
        context["subscriptions"] = get_active_subscriptions_grouped_by_product_type(
            self.object, today, include_future_subscriptions=True, cache=cache
        )
        context["bakery_enabled"] = settings.BAKERY_ENABLED
        bidding_round_enabled = BiddingRoundViewService.is_feature_flag_enabled(cache)
        context["open_bidding_round"] = (
            BiddingRoundService.get_current_open_round(cache=cache)
            if bidding_round_enabled
            else None
        )
        context["bidding_round_display_name"] = gettext("Beitragsrunde")
        next_growing_period = TapirCache.get_first_growing_period_starting_after(
            reference_date=get_today(cache=cache), cache=cache
        )
        for subscriptions in context["subscriptions"].values():
            for subscription in subscriptions:
                price_at_renewal_date = 0
                if next_growing_period:
                    price_at_renewal_date = (
                        SubscriptionPriceCalculator.get_monthly_price(
                            subscription=subscription,
                            reference_date=next_growing_period.start_date,
                            cache=cache,
                        )
                    )
                subscription.price_at_renewal_date = price_at_renewal_date

        product_types = get_active_product_types(reference_date=next_month, cache=cache)
        types_to_remove = []
        product_type_names = [product_type.name for product_type in product_types]
        for key in context["subscriptions"].keys():
            if key not in product_type_names:
                types_to_remove.append(key)
        for key in types_to_remove:
            del context["subscriptions"][key]

        share_ownerships = list(
            CoopShareTransaction.objects.filter(member=self.object).order_by(
                "timestamp"
            )
        )

        subscription_automatic_renewal = get_parameter_value(
            ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
        )
        if not subscription_automatic_renewal:
            self.add_renewal_notice_context(context, next_month, today, cache=cache)

        subs_in_trial = TrialPeriodManager.get_subscriptions_in_trial_period(
            self.object.id, cache=cache
        )
        context["subscriptions_in_trial"] = []
        if subs_in_trial and not subscription_automatic_renewal:
            context["show_trial_period_notice"] = True
            context["subscriptions_in_trial"].extend(subs_in_trial)
            next_trial_end_date = None
            for subscription in subs_in_trial:
                trial_end_date = TrialPeriodManager.get_last_day_of_trial_period(
                    subscription, cache=cache
                )
                if next_trial_end_date is None or trial_end_date < next_trial_end_date:
                    next_trial_end_date = trial_end_date
            context["next_trial_end_date"] = next_trial_end_date
        coop_entry_date = CoopMembershipCancellationManager.get_coop_entry_date(
            self.object, cache=cache
        )
        if (
            coop_entry_date is not None
            and coop_entry_date > today
            and self.object.coopsharetransaction_set.aggregate(
                quantity=Sum(F("quantity"))
            )["quantity"]
            > 0
            and not subscription_automatic_renewal
        ):
            context["show_trial_period_notice"] = True
            context["subscriptions_in_trial"].append(
                MembershipTextService.get_membership_text(cache=cache)
            )
            context["next_trial_end_date"] = (
                share_ownerships[0].valid_at + relativedelta(days=-1)
                if "next_trial_end_date" not in context
                else context["next_trial_end_date"]
            )

        email_change_request = EmailChangeRequest.objects.filter(
            user_id=self.object.id
        ).first()
        if email_change_request is not None:
            context["email_change_request"] = {
                "new_email": email_change_request.new_email
            }

        context["jokersEnabled"] = (
            "true"
            if get_parameter_value(ParameterKeys.JOKERS_ENABLED, cache=cache)
            else "false"
        )
        members_can_change_pickup_location = get_parameter_value(
            key=ParameterKeys.MEMBERS_CAN_CHANGE_PICKUP_LOCATION, cache=cache
        )
        context["canChangePickupLocation"] = (
            "true"
            if self.request.user.has_perm(Permission.Accounts.MANAGE)
            or members_can_change_pickup_location
            else "false"
        )
        context["membersCanChangePickupLocationThemselves"] = (
            "true" if members_can_change_pickup_location else "false"
        )
        context["contactEmail"] = get_parameter_value(
            key=ParameterKeys.SITE_EMAIL, cache=cache
        )
        context["pickupLocationLabel"] = get_parameter_value(
            key=ParameterKeys.MEMBER_DASHBOARD_PICKUP_LOCATION_LABEL, cache=cache
        )
        context["jokerWording"] = JokerWordingService.get_wording_as_json(cache=cache)
        context["donationsEnabled"] = (
            "false"
            if get_parameter_value(ParameterKeys.DELIVERY_DONATION_MODE, cache=cache)
            == DELIVERY_DONATION_MODE_DISABLED
            else "true"
        )
        context["subscriptionAutomaticRenewal"] = get_parameter_value(
            ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
        )

        context["show_coop_shares"] = legal_status_is_cooperative(cache=cache)
        context["show_association_membership"] = legal_status_is_association(
            cache=cache
        ) and get_parameter_value(
            key=ParameterKeys.ASSOCIATIONS_ENABLE_ASSOCIATION_MEMBERSHIPS, cache=cache
        )

        context["payment_rhythm"] = MemberPaymentRhythmService.get_rhythm_display_name(
            MemberPaymentRhythmService.get_member_payment_rhythm(
                member=self.object, reference_date=today, cache=cache
            )
        )

        future_rhythm = (
            MemberPaymentRhythm.objects.filter(member=self.object, valid_from__gt=today)
            .order_by("valid_from")
            .first()
        )
        if future_rhythm is not None:
            context["payment_rhythm"] = (
                f"Aktuell: {context["payment_rhythm"]}. Ab dem {format_date(future_rhythm.valid_from)}: {MemberPaymentRhythmService.get_rhythm_display_name(future_rhythm.rhythm)}"
            )

        self.add_payment_export_exclusion_context(
            context=context, today=today, cache=cache
        )

        context["show_mail_category_content"] = MailCategory.objects.exists()
        context["extra_email_addresses_enabled"] = get_parameter_value(
            key=ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES, cache=cache
        )

        invoice_enabled = settings.INVOICE_MODULE_ENABLED and get_parameter_value(
            key=ParameterKeys.INVOICE_ENABLED, cache=cache
        )
        members_can_see_own_payments = get_parameter_value(
            key=ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, cache=cache
        )
        is_invoice_admin = self.request.user.has_perm(Permission.Payments.VIEW)
        context["is_invoice_admin"] = is_invoice_admin
        context["show_invoice_card"] = invoice_enabled and (
            is_invoice_admin or members_can_see_own_payments
        )
        if context["show_invoice_card"]:
            self.add_invoice_period_context(context=context, today=today, cache=cache)
        # With invoicing on, an admin still gets the invoice card. The payments card would only
        # duplicate it for members (it lists the payments of the older periods itself).
        context["show_payments_card"] = not invoice_enabled and (
            self.request.user.has_perm(Permission.Coop.MANAGE)
            or members_can_see_own_payments
        )

        context["show_contract_edit"] = self.request.user.has_perm(
            Permission.Coop.MANAGE
        ) or get_parameter_value(
            key=ParameterKeys.MEMBERS_CAN_UPDATE_THEIR_CONTRACTS, cache=cache
        )

        context["delivery_charge_enabled"] = get_parameter_value(
            key=ParameterKeys.DELIVERY_CHARGE_PER_PICKUP_LOCATION_ENABLED, cache=cache
        )

        context["show_mailing_list_content"] = settings.MAILING_LISTS_ENABLED

        self.add_delivery_address_context(context=context, today=today, cache=cache)
        self.add_help_links_context(context=context, cache=cache)
        self.add_link_card_context(context=context, cache=cache)

        context["cache"] = cache

        return context

    def add_payment_export_exclusion_context(
        self, context: dict, today: datetime.date, cache: dict
    ):
        context["payment_export_exclusion_enabled"] = get_parameter_value(
            key=ParameterKeys.PAYMENT_EXPORT_EXCLUSION_ENABLED, cache=cache
        )
        if not context["payment_export_exclusion_enabled"]:
            return

        context["payment_export_exclusion_period"] = (
            PaymentExportExclusionPeriodService.get_current_or_next_period(
                member_id=self.object.id, reference_date=today, cache=cache
            )
        )

    @staticmethod
    def add_help_links_context(context: dict, cache: dict):
        context["general_faq_link"] = get_parameter_value(
            key=ParameterKeys.SITE_GENERAL_FAQ_LINK, cache=cache
        )
        context["member_area_guide_link"] = get_parameter_value(
            key=ParameterKeys.SITE_FAQ_LINK, cache=cache
        )

    @staticmethod
    def add_link_card_context(context: dict, cache: dict):
        enabled = get_parameter_value(
            key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_ENABLED, cache=cache
        )
        url = get_parameter_value(
            key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_URL, cache=cache
        )
        if not enabled or url == "":
            context["link_card"] = None
            return

        context["link_card"] = {
            "url": url,
            "title": get_parameter_value(
                key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_TITLE, cache=cache
            ),
            "text": get_parameter_value(
                key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_TEXT, cache=cache
            ),
            "button_text": get_parameter_value(
                key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_BUTTON_TEXT, cache=cache
            ),
            "help_text": get_parameter_value(
                key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_HELP_TEXT, cache=cache
            ),
        }
    def add_invoice_period_context(
        self, context: dict, today: datetime.date, cache: dict
    ):
        """The "Rechnungen" card shows one growing period at a time, chosen via a dropdown.

        ``?invoice_period=<growing period id>`` selects the period; without the parameter the
        card shows the current one. The rows are built with ``MemberInvoiceOverviewService``, so a
        missing current or next invoice appears as a preview exactly like before.
        """
        growing_periods = TapirCache.get_all_growing_periods_ascending(cache=cache)
        current_period = TapirCache.get_growing_period_at_date(
            reference_date=today, cache=cache
        )
        if not growing_periods or current_period is None:
            context["invoice_period_options"] = []
            context["selected_invoice_period_id"] = None
            context["selected_invoice_period_rows"] = []
            return

        try:
            current_index = growing_periods.index(current_period)
        except ValueError:
            context["invoice_period_options"] = []
            context["selected_invoice_period_id"] = None
            context["selected_invoice_period_rows"] = []
            return

        # The dropdown lists the current period first, then the next one (if any), then the past
        # ones, newest first. The value is normalized per growing period id; an unknown id falls
        # back to the current period.
        following_periods = growing_periods[current_index + 1 : current_index + 2]
        past_periods = list(reversed(growing_periods[:current_index]))
        invoice_period_id = self.request.GET.get("invoice_period")
        selected_period = next(
            (
                growing_period
                for growing_period in growing_periods
                if str(growing_period.id) == invoice_period_id
            ),
            current_period,
        )

        def period_title(growing_period: GrowingPeriod) -> str:
            # Only the date range: the "Vertragsperiode" label sits above the dropdown, and a
            # long prefix would make the options too wide for the card.
            return (
                f"{format_date(growing_period.start_date)}"
                f" – {format_date(growing_period.end_date)}"
            )

        # Previews need the payments the builder estimates for the coming months; the overview
        # computes the same set for the current and the next period.
        estimated_payments = MemberInvoiceOverviewService.get_estimated_payments(
            member=self.object,
            growing_periods=[current_period, *following_periods],
            cache=cache,
        )
        context["invoice_period_options"] = [
            {
                "id": growing_period.id,
                "title": period_title(growing_period),
                "is_current": growing_period == current_period,
            }
            for growing_period in (
                [current_period, *following_periods, *past_periods]
            )
        ]
        context["selected_invoice_period_id"] = selected_period.id
        context["selected_invoice_period_rows"] = (
            MemberInvoiceOverviewService.build_rows(
                member=self.object,
                growing_period=selected_period,
                estimated_payments=estimated_payments,
                today=today,
                cache=cache,
            )
        )

    def add_delivery_address_context(
        self, context: dict, today: datetime.date, cache: dict
    ):
        context["has_home_delivery"] = (
            len(
                MemberPickupLocationGetter.get_current_and_future_home_delivery_locations(
                    member_id=self.object.id, reference_date=today, cache=cache
                )
            )
            > 0
        )
        if not context["has_home_delivery"]:
            return

        delivery_address = MemberDeliveryAddressGetter.get_delivery_address(
            address_owner=self.object
        )
        context["delivery_address_complete"] = HomeDeliveryAddressValidator.is_complete(
            delivery_address=delivery_address
        )
        context["delivery_address"] = UserUtils.build_display_address(
            street=delivery_address.street,
            street_2=delivery_address.street_2,
            postcode=delivery_address.postcode,
            city=delivery_address.city,
        )

    def add_renewal_notice_context(self, context, next_month, today, cache: dict):
        """
        Renewal notice:
        - show_renewal_warning = less than 3 months before next period starts
        - add_shares_disallowed = less than 1 month
        - renewal_status = "unknown", "renewed", "cancelled"
        """
        if not get_active_subscriptions().filter(member_id=self.object.id).exists():
            return

        next_growing_period = TapirCache.get_first_growing_period_starting_after(
            reference_date=today, cache=cache
        )
        if not (
            next_growing_period
            and (today + relativedelta(months=3)) >= next_growing_period.start_date
        ):
            return

        context["next_available_product_types"] = [
            p.name
            for p in get_available_product_types(
                next_growing_period.start_date, cache=cache
            )
        ]

        context["next_period"] = next_growing_period
        context["add_shares_disallowed"] = (
            next_month >= next_growing_period.start_date
        )  # 1 month before

        base_product_type = (
            ProductType.objects.filter(must_be_subscribed_to=True)
            .order_by("name")
            .first()
        )
        if base_product_type is None:
            context["show_renewal_warning"] = False
            return

        harvest_share_subs = context["subscriptions"][base_product_type.name]
        context["base_product_type_name"] = base_product_type.name

        if len(harvest_share_subs) < 1:
            context["show_renewal_warning"] = False
            return  # no harvest share subs, nothing to renew. Member can add subscriptions via the "+" button
        else:
            context["show_renewal_warning"] = True

        context["contract_end_date"] = contract_end_date = (
            format_date(harvest_share_subs[0].end_date)
            if type(harvest_share_subs[0]) is Subscription
            else None
        )
        cancelled = any(
            (None if type(sub) is dict else sub.cancellation_ts) is not None
            for sub in harvest_share_subs
        )

        future_subs = get_active_and_future_subscriptions(
            next_growing_period.start_date, cache=cache
        ).filter(member_id=self.object.id)
        has_future_subs = future_subs.exists()
        if cancelled and not has_future_subs:
            context["renewal_status"] = (
                "cancelled"  # --> show cancellation confirmation
            )
        elif has_future_subs:
            context["renewal_status"] = "renewed"  # --> show renewal confirmation
            if not future_subs.filter(
                cancellation_ts__isnull=True
            ).exists():  # --> renewed but cancelled
                context["show_renewal_warning"] = False
        else:
            has_capacity_next_growing_period = (
                next_growing_period
                and base_product_type.name in context["next_available_product_types"]
            )
            if has_capacity_next_growing_period:
                context["renewal_status"] = "unknown"  # --> show renewal notice
            elif WaitingListEntry.objects.filter(
                email=self.object.email,
            ).exists():
                context["renewal_status"] = "waitlist"  # --> show waitlist confirmation
            else:
                context["renewal_status"] = "no_capacity"  # --> show waitlist

        context["renewal_alert"] = {
            "unknown": {
                "header": self.format_param(
                    ParameterKeys.MEMBER_RENEWAL_ALERT_UNKOWN_HEADER,
                    contract_end_date,
                    next_growing_period,
                    cache=cache,
                ),
                "content": self.format_param(
                    ParameterKeys.MEMBER_RENEWAL_ALERT_UNKOWN_CONTENT,
                    contract_end_date,
                    next_growing_period,
                    cache=cache,
                ),
            },
            "cancelled": {
                "header": self.format_param(
                    ParameterKeys.MEMBER_RENEWAL_ALERT_CANCELLED_HEADER,
                    contract_end_date,
                    next_growing_period,
                    cache=cache,
                ),
                "content": self.format_param(
                    ParameterKeys.MEMBER_RENEWAL_ALERT_CANCELLED_CONTENT,
                    contract_end_date,
                    next_growing_period,
                    cache=cache,
                ),
            },
            "renewed": {
                "header": self.format_param(
                    ParameterKeys.MEMBER_RENEWAL_ALERT_RENEWED_HEADER,
                    contract_end_date,
                    next_growing_period,
                    cache=cache,
                ),
                "content": self.format_param(
                    ParameterKeys.MEMBER_RENEWAL_ALERT_RENEWED_CONTENT,
                    contract_end_date,
                    next_growing_period,
                    cache=cache,
                    contract_list="<br/>".join(
                        f"- {subscription}" for subscription in future_subs
                    )
                    + "<br/>",
                ),
            },
            "no_capacity": {
                "header": self.format_param(
                    ParameterKeys.MEMBER_RENEWAL_ALERT_WAITLIST_HEADER,
                    contract_end_date,
                    next_growing_period,
                    cache=cache,
                ),
                "content": self.format_param(
                    ParameterKeys.MEMBER_RENEWAL_ALERT_WAITLIST_CONTENT,
                    contract_end_date,
                    next_growing_period,
                    cache=cache,
                ),
            },
        }

    def format_param(
        self,
        key: str,
        contract_end_date: str,
        next_growing_period: GrowingPeriod,
        cache: dict,
        **kwargs,
    ):
        return get_parameter_value(key, cache=cache).format(
            member=self.object,
            contract_end_date=contract_end_date,
            next_period_start_date=format_date(next_growing_period.start_date),
            next_period_end_date=format_date(next_growing_period.end_date),
            **kwargs,
        )
