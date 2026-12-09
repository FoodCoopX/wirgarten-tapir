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
