from django.urls import reverse

from tapir.mail.models import MailCategory, MailCategoryMode
from tapir.mail.tests.factories import MailSegmentFactory
from tapir.mail.tests.test_utils import add_mail_segment_provider
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestMailCategoryViewSetCreate(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        add_mail_segment_provider(
            self,
            lambda: {
                "test_segment": MailSegmentFactory.build(
                    get_queryset=Member.objects.all
                )
            },
        )

    def test_create_withDynamicSegment_savesAllFields(self):
        response = self.client.post(
            reverse("mailcategory-list"),
            data={
                "name": "Test category",
                "mode": MailCategoryMode.ALWAYS_ON,
                "available_for_external_recipients": True,
                "dynamic_segment_name": "test_segment",
            },
            content_type="application/json",
        )

        self.assertStatusCode(response, 201)
        category = MailCategory.objects.get()
        self.assertEqual("Test category", category.name)
        self.assertEqual(MailCategoryMode.ALWAYS_ON, category.mode)
        self.assertTrue(category.available_for_external_recipients)
        self.assertEqual("test_segment", category.dynamic_segment_name)
        self.assertEqual("Mail-Kategorie:Test category", category.static_segment.name)
