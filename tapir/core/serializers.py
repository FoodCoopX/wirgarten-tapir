from rest_framework import serializers

from tapir.core.filters.member_list_filter import ContractStatusFilterState
from tapir.mail.models import MailCategory
from tapir.wirgarten.serializers import MemberExtraEmailSerializer


class MemberMailCategoryRequestSerializer(serializers.Serializer):
    categories_registered_to = serializers.DictField(child=serializers.BooleanField())
    member_id = serializers.CharField()


class MemberExtraMailDataSerializer(serializers.Serializer):
    extra_mails = MemberExtraEmailSerializer(many=True)
    explanation_text = serializers.CharField()
    confirmation_link_validity_days = serializers.IntegerField()
    management_link_validity_hours = serializers.IntegerField()
    has_mail_categories = serializers.BooleanField()
    mailing_lists_enabled = serializers.BooleanField()
    receives_direct_mails_by_default = serializers.BooleanField()


class MemberExtraEmailCreateRequest(serializers.Serializer):
    member_id = serializers.CharField()
    extra_email = serializers.EmailField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    receives_direct_mails = serializers.BooleanField()


class MemberExtraEmailUpdateRequest(serializers.Serializer):
    extra_email_id = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    receives_direct_mails = serializers.BooleanField()


class MemberExtraEmailSendManagementLinkRequest(serializers.Serializer):
    extra_email_id = serializers.CharField()


class MailingListSerializer(serializers.Serializer):
    name = serializers.CharField()
    display_name = serializers.CharField()
    advertised = serializers.BooleanField()
    moderated = serializers.BooleanField()
    description = serializers.CharField()


class MailingListAdminSerializer(MailingListSerializer):
    nb_recipients = serializers.IntegerField()
    nb_held_messages = serializers.IntegerField()


class MailingListCreateSerializer(serializers.Serializer):
    name = serializers.CharField()
    display_name = serializers.CharField(allow_blank=True)
    advertised = serializers.BooleanField()
    moderated = serializers.BooleanField()
    description = serializers.CharField(allow_blank=True)


class MailingListRecipientExtraEmailMemberSerializer(serializers.Serializer):
    display_name = serializers.CharField()
    email = serializers.EmailField()


class MailingListRecipientSerializer(serializers.Serializer):
    address = serializers.EmailField()
    user_confirmed = serializers.BooleanField()
    link_to_member_profile = serializers.CharField(allow_null=True)
    extra_email_member = MailingListRecipientExtraEmailMemberSerializer(allow_null=True)


class MailingListHeldMessageSerializer(serializers.Serializer):
    request_id = serializers.IntegerField()
    sender = serializers.CharField()
    sender_name = serializers.CharField(allow_null=True)
    formatted_member_number = serializers.CharField(allow_null=True)
    link_to_member_profile = serializers.CharField(allow_null=True)
    subject = serializers.CharField(allow_blank=True)
    reason = serializers.CharField(allow_blank=True)
    hold_date = serializers.DateTimeField()
    body = serializers.CharField(allow_blank=True)
    body_converted_from_html = serializers.BooleanField()


class MailingListModerateHeldMessageRequestSerializer(serializers.Serializer):
    list_name = serializers.CharField()
    request_id = serializers.IntegerField()
    moderation_action = serializers.ChoiceField(choices=["accept", "reject", "discard"])


class MailingListSubscribeExternalRecipientRequestSerializer(serializers.Serializer):
    address = serializers.EmailField()
    first_name = serializers.CharField(max_length=100)
    list_name = serializers.CharField()


class MailingListUnsubscribeRecipientRequestSerializer(serializers.Serializer):
    address = serializers.EmailField()
    list_name = serializers.CharField()


class MailingListSubscribeInternalRecipientRequestSerializer(serializers.Serializer):
    member_id = serializers.CharField()
    list_name = serializers.CharField()


class MemberMailingListDataResponseSerializer(serializers.Serializer):
    belongs_to_former_member = serializers.BooleanField()
    available_lists = MailingListSerializer(many=True)
    subscribed_lists = serializers.ListField(child=serializers.CharField())
    waiting_for_confirmation_lists = serializers.ListField(
        child=serializers.CharField()
    )


class MailingListSummaryEntrySerializer(serializers.Serializer):
    name = serializers.CharField()
    display_name = serializers.CharField()
    advertised = serializers.BooleanField()


class MailingListSummarySerializer(serializers.Serializer):
    belongs_to_former_member = serializers.BooleanField()
    nb_available_lists = serializers.IntegerField()
    subscribed_lists = MailingListSummaryEntrySerializer(many=True)
    invitations = MailingListSummaryEntrySerializer(many=True)


class MemberDataFieldSerializer(serializers.Serializer):
    name = serializers.CharField()
    label = serializers.CharField()
    value = serializers.CharField(allow_null=True)


class MemberDataSectionSerializer(serializers.Serializer):
    key = serializers.CharField()
    title = serializers.CharField()
    purpose = serializers.CharField()
    retention = serializers.CharField()
    records = serializers.ListField(child=MemberDataFieldSerializer(many=True))


class MemberDataLogOverviewSerializer(serializers.Serializer):
    type = serializers.CharField()
    count = serializers.IntegerField()
    first = serializers.DateTimeField()
    last = serializers.DateTimeField()


class MemberDataMailOverviewSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    first = serializers.DateTimeField(allow_null=True)
    last = serializers.DateTimeField(allow_null=True)


class MemberDataMemberSerializer(serializers.Serializer):
    id = serializers.CharField()
    member_no = serializers.IntegerField(allow_null=True)
    name = serializers.CharField()


class MemberDataDisclosureSerializer(serializers.Serializer):
    generated_at = serializers.DateTimeField()
    member = MemberDataMemberSerializer()
    sections = MemberDataSectionSerializer(many=True)
    log_overview = MemberDataLogOverviewSerializer(many=True)
    mail_overview = MemberDataMailOverviewSerializer()
    pdf_url = serializers.CharField()


class SubscriptionManagementCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MailCategory
        fields = ["id", "name", "mode"]


class SubscriptionManagementCategoriesSerializer(serializers.Serializer):
    categories = SubscriptionManagementCategorySerializer(many=True)
    categories_registered_to = serializers.DictField(child=serializers.BooleanField())


class SubscriptionManagementExtraPartSerializer(
    SubscriptionManagementCategoriesSerializer
):
    member_first_name = serializers.CharField()
    receives_direct_mails = serializers.BooleanField()


class SubscriptionManagementExternalPartSerializer(
    SubscriptionManagementCategoriesSerializer
):
    first_name = serializers.CharField()


class SubscriptionManagementDataSerializer(serializers.Serializer):
    address = serializers.CharField()
    extra = SubscriptionManagementExtraPartSerializer(allow_null=True)
    external = SubscriptionManagementExternalPartSerializer(allow_null=True)
    mailing_lists = MailingListSummarySerializer(allow_null=True)


class SubscriptionManagementCategoriesRequest(serializers.Serializer):
    token = serializers.CharField()
    categories_registered_to = serializers.DictField(child=serializers.BooleanField())


class SubscriptionManagementExternalRequest(SubscriptionManagementCategoriesRequest):
    first_name = serializers.CharField()


class SubscriptionManagementMailingListRequest(serializers.Serializer):
    token = serializers.CharField()
    list_name = serializers.CharField()


class MailingListTemplateSerializer(serializers.Serializer):
    template_name = serializers.CharField()
    label = serializers.CharField()
    placeholders = serializers.ListField(child=serializers.CharField())
    default_text = serializers.CharField(allow_blank=True)
    instance_text = serializers.CharField(allow_blank=True, allow_null=True)
    list_text = serializers.CharField(allow_blank=True, allow_null=True)


class MailingListTemplateUpdateRequestSerializer(serializers.Serializer):
    template_name = serializers.CharField()
    list_name = serializers.CharField(required=False, allow_null=True)
    text = serializers.CharField(allow_blank=True, trim_whitespace=False)


class SelectOptionSerializer(serializers.Serializer):
    id = serializers.CharField()
    label = serializers.CharField()


class MemberListRowSerializer(serializers.Serializer):
    id = serializers.CharField()
    member_number = serializers.CharField(allow_null=True)
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    email = serializers.CharField()
    email_verified = serializers.BooleanField()
    phone_number = serializers.CharField(allow_null=True)
    coop_shares_total_value = serializers.FloatField(allow_null=True)
    deposit_agreed = serializers.FloatField(allow_null=True)
    deposit_exported = serializers.FloatField(allow_null=True)
    deposit_agreement_requested = serializers.BooleanField(allow_null=True)
    monthly_payment = serializers.FloatField()
    current_contribution = serializers.FloatField(allow_null=True)
    future_contribution_amount = serializers.FloatField(allow_null=True)
    future_contribution_start_date = serializers.DateField(allow_null=True)
    pickup_location_name = serializers.CharField(allow_null=True)
    has_pickup_location_without_subscription = serializers.BooleanField()
    entry_date = serializers.DateField(allow_null=True)
    exit_date = serializers.DateField(allow_null=True)


class MemberListPageSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    results = MemberListRowSerializer(many=True)


class MemberListConfigSerializer(serializers.Serializer):
    is_cooperative = serializers.BooleanField()
    is_association = serializers.BooleanField()
    show_deposits = serializers.BooleanField()
    delivery_charge_enabled = serializers.BooleanField()
    pickup_locations = SelectOptionSerializer(many=True)
    membership_types = SelectOptionSerializer(many=True)
    deposit_statuses = SelectOptionSerializer(many=True)
    contract_status_filter_state = serializers.ChoiceField(
        choices=ContractStatusFilterState.choices
    )
    contract_statuses = SelectOptionSerializer(many=True)
