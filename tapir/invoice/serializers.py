from rest_framework import serializers

from tapir.core.serializers import SelectOptionSerializer
from tapir.invoice.models import Invoice, InvoiceItem


class InvoiceItemSerializer(serializers.ModelSerializer):
    description = serializers.CharField(read_only=True)

    class Meta:
        model = InvoiceItem
        fields = [
            "id",
            "description",
            "kind",
            "quantity",
            "unit_price_net",
            "tax_rate",
            "tax_category",
            "tax_exemption_reason",
            "tax_exemption_reason_code",
            "amount_net",
            "amount_gross",
        ]


class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id",
            "number",
            "purpose",
            "status",
            "period_start",
            "period_end",
            "invoice_date",
            "due_date",
            "created_at",
            "sent_at",
            "items",
        ]


class InvoiceCancelRequestSerializer(serializers.Serializer):
    create_credit_note = serializers.BooleanField(
        default=False,
        help_text="Create the credit note that corrects the cancelled document.",
    )


class InvoiceReissueResponseSerializer(serializers.Serializer):
    cancelled = InvoiceSerializer(allow_null=True, required=False)
    replacement = InvoiceSerializer()


class InvoiceAdminListItemSerializer(serializers.Serializer):
    description = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=2)
    unit_price_gross = serializers.DecimalField(max_digits=12, decimal_places=2)
    payments_url = serializers.CharField()


class InvoiceAdminListContractLinkSerializer(serializers.Serializer):
    label = serializers.CharField(allow_null=True)
    url = serializers.CharField()


class InvoiceAdminListRowSerializer(serializers.Serializer):
    invoice_id = serializers.CharField()
    number = serializers.CharField(allow_null=True)
    document_url = serializers.CharField()
    member_display_name = serializers.CharField()
    member_url = serializers.CharField()
    invoice_date = serializers.DateField()
    sent_at = serializers.DateTimeField(allow_null=True)
    status = serializers.CharField()
    status_label = serializers.CharField()
    purpose = serializers.CharField()
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    is_credit_note = serializers.BooleanField()
    # The actions only run while their requirement holds; the page enables the buttons from these.
    deletable = serializers.BooleanField()
    cancellable = serializers.BooleanField()
    reissuable = serializers.BooleanField()
    mailable = serializers.BooleanField()
    has_credit_note = serializers.BooleanField()
    invoice_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, allow_null=True
    )
    credit_note_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, allow_null=True
    )
    items = InvoiceAdminListItemSerializer(many=True)
    contract_links = InvoiceAdminListContractLinkSerializer(many=True)


class InvoiceAdminListPageSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    results = InvoiceAdminListRowSerializer(many=True)
    invoice_total_sum = serializers.DecimalField(max_digits=12, decimal_places=2)
    credit_note_total_sum = serializers.DecimalField(max_digits=12, decimal_places=2)


class InvoiceAdminListConfigSerializer(serializers.Serializer):
    members = SelectOptionSerializer(many=True)
    periods = SelectOptionSerializer(many=True)
    months = SelectOptionSerializer(many=True)
    years = SelectOptionSerializer(many=True)
    statuses = SelectOptionSerializer(many=True)
    can_manage = serializers.BooleanField()
