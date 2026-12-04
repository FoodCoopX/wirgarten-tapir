import datetime
from decimal import Decimal

from django_test_migrations.contrib.unittest_case import MigratorTestCase

from tapir.wirgarten.tests.migrations.migration_test_helpers import create_mandate_ref

MIGRATION_BEFORE = ("wirgarten", "0164_pickuplocation_hidden_in_bestell_wizard")
MIGRATION_AFTER = ("wirgarten", "0165_payment_status_open_exported")


class PaymentStatusMigratorTestCase(MigratorTestCase):
    migrate_from = MIGRATION_BEFORE
    migrate_to = MIGRATION_AFTER


def create_status_mandate_ref(state):
    return create_mandate_ref(state, 1, ref="STATUS/REF/1")


def create_status_payment(state, mandate_ref, status: str, day: int):
    return state.apps.get_model("wirgarten", "Payment").objects.create(
        due_date=datetime.date(year=2025, month=6, day=day),
        mandate_ref_id=mandate_ref.ref,
        amount=Decimal("10.00"),
        status=status,
        type="Ernteanteile",
    )


class TestPaymentStatusForward(PaymentStatusMigratorTestCase):
    def prepare(self):
        mandate_ref = create_status_mandate_ref(self.old_state)
        self.open_payment = create_status_payment(
            state=self.old_state, mandate_ref=mandate_ref, status="DUE", day=1
        )
        self.exported_payment = create_status_payment(
            state=self.old_state, mandate_ref=mandate_ref, status="PAID", day=2
        )

    def test_forward_mapsTheOldValuesToTheNewVocabulary(self):
        payment_class = self.new_state.apps.get_model("wirgarten", "Payment")

        self.assertEqual(
            "OPEN", payment_class.objects.get(id=self.open_payment.id).status
        )
        self.assertEqual(
            "EXPORTED", payment_class.objects.get(id=self.exported_payment.id).status
        )


class TestPaymentStatusBackward(PaymentStatusMigratorTestCase):
    migrate_from = MIGRATION_AFTER
    migrate_to = MIGRATION_BEFORE

    def prepare(self):
        mandate_ref = create_status_mandate_ref(self.old_state)
        self.open_payment = create_status_payment(
            state=self.old_state, mandate_ref=mandate_ref, status="OPEN", day=1
        )
        self.exported_payment = create_status_payment(
            state=self.old_state, mandate_ref=mandate_ref, status="EXPORTED", day=2
        )

    def test_backward_restoresTheOldValues(self):
        payment_class = self.new_state.apps.get_model("wirgarten", "Payment")

        self.assertEqual(
            "DUE", payment_class.objects.get(id=self.open_payment.id).status
        )
        self.assertEqual(
            "PAID", payment_class.objects.get(id=self.exported_payment.id).status
        )
