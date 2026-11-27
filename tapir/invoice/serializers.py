from rest_framework import serializers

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
