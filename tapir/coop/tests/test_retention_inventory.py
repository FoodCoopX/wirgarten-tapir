"""Read-only GDPR audit inventory; not a compliance test."""
from django.apps import apps
from django.test import SimpleTestCase


class TestRetentionInventory(SimpleTestCase):
    def test_inventory_all_member_dependencies(self):
        from tapir.wirgarten.models import Member
        from tapir.accounts.models import TapirUser

        targets = {Member, TapirUser}
        rows = []
        for model in apps.get_models(include_auto_created=True):
            for field in model._meta.get_fields():
                if not getattr(field, "concrete", False):
                    continue
                if getattr(field, "related_model", None) in targets:
                    remote = getattr(field, "remote_field", None)
                    policy = getattr(getattr(remote, "on_delete", None), "__name__", "-")
                    rows.append((model._meta.label, field.name, policy))
        print("\nGDPR direct identity dependencies:")
        for row in sorted(rows):
            print(" | ".join(row))
        self.assertTrue(any(row[0].endswith(".Subscription") for row in rows))
        self.assertTrue(any(row[0].endswith(".LogEntry") for row in rows))
