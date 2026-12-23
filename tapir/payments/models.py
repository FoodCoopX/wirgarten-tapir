import datetime

from django.db import models

from tapir.core.models import TapirModel
from tapir.deliveries.models import Joker
from tapir.log.models import LogEntry, ModelLogEntry, UpdateModelLogEntry
from tapir.wirgarten.models import Member, PickupLocation
from tapir.wirgarten.utils import format_date


class MemberPaymentRhythm(TapirModel):
    class Rhythm(models.TextChoices):
        MONTHLY = "monthly", "Monatlich"
        QUARTERLY = "quarterly", "Vierteljährlich"
        SEMIANNUALLY = "semiannually", "Halbjährlich"
        YEARLY = "yearly", "Jährlich"

    member = models.ForeignKey(Member, on_delete=models.CASCADE)
    rhythm = models.CharField(choices=Rhythm, max_length=20)
    valid_from = models.DateField()

    def __str__(self):
        return f"{self.member} - {self.rhythm} - {format_date(self.valid_from)}"


class MemberPaymentRhythmChangeLogEntry(LogEntry):
    template_name = "payments/log/member_payment_change_log_entry.html"

    old_rhythm = models.CharField()
    new_rhythm = models.CharField()
    valid_from = models.DateField()

    def populate_rhythm(
        self,
        old_rhythm: str,
        new_rhythm: str,
        valid_from: datetime.date,
        actor=None,
        user=None,
    ):
        super().populate(actor=actor, user=user)
        self.old_rhythm = old_rhythm
        self.new_rhythm = new_rhythm
        self.valid_from = valid_from

        return self

    def get_context_data(self):
        from tapir.payments.services.member_payment_rhythm_service import (
            MemberPaymentRhythmService,
        )

        context_data = super().get_context_data()
        context_data["old_rhythm"] = MemberPaymentRhythmService.get_rhythm_display_name(
            self.old_rhythm
        )
        context_data["new_rhythm"] = MemberPaymentRhythmService.get_rhythm_display_name(
            self.new_rhythm
        )
        context_data["valid_from"] = format_date(self.valid_from)
        return context_data


class MemberCredit(TapirModel):
    PLACEHOLDER_PURPOSE = "TODO, warten auf US 2.2 und 2.6"

    due_date = models.DateField()
    member = models.ForeignKey(Member, on_delete=models.CASCADE)
    amount = models.DecimalField(decimal_places=2, max_digits=8)
    purpose = models.CharField(max_length=1024)
    comment = models.TextField()
    settled_on = models.DateTimeField(null=True, blank=True, default=None)
    source = models.CharField(max_length=1024)
    pickup_location = models.ForeignKey(
        PickupLocation, on_delete=models.PROTECT, null=True
    )
    joker = models.OneToOneField(Joker, on_delete=models.PROTECT, null=True)
    payout_payment = models.OneToOneField(
        "wirgarten.Payment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="member_credit",
    )

    def __str__(self):
        return f"{self.member} Due:{self.due_date} Amount:{self.amount} Comment:{self.comment} Settled:{format_date(self.settled_on)}"


class MemberCreditCreatedLogEntry(ModelLogEntry):
    template_name = "payments/log/member_credit_created_log_entry.html"


class MemberCreditSettledLogEntry(ModelLogEntry):
    template_name = "payments/log/member_credit_settled_log_entry.html"


class PaymentExportExclusionPeriod(TapirModel):
    member = models.ForeignKey(Member, on_delete=models.CASCADE)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    comment = models.TextField(blank=True)

    def __str__(self):
        return f"{self.member} - {format_date(self.start_date)} - {format_date(self.end_date)}"


class PaymentExportExclusionPeriodCreatedLogEntry(ModelLogEntry):
    template_name = (
        "payments/log/payment_export_exclusion_period_created_log_entry.html"
    )


class PaymentExportExclusionPeriodDeletedLogEntry(ModelLogEntry):
    template_name = (
        "payments/log/payment_export_exclusion_period_deleted_log_entry.html"
    )


class PaymentExportExclusionPeriodUpdatedLogEntry(UpdateModelLogEntry):
    template_name = (
        "payments/log/payment_export_exclusion_period_updated_log_entry.html"
    )
    excluded_fields = ["updated_at"]
