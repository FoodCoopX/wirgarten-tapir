from django.test import override_settings
from django_test_migrations.contrib.unittest_case import MigratorTestCase


@override_settings(SITE_URL="https://tapir.example.com")
class TestSelfHostEasyEmailDefaultImagesForward(MigratorTestCase):
    migrate_from = [("tapir_mail", "0057_unique_external_recipient_email")]
    migrate_to = [("tapir_mail", "0058_self_host_easy_email_default_images")]

    FACEBOOK_URL = "https://easy-email-m-ryan.vercel.app/images/acbae5eb-efa4-4eb6-866c-f421e740b713-ad3c92b1-9cdb-4a7b-aad3-75ad809db8a3.png"
    UNKNOWN_URL = "https://easy-email-m-ryan.vercel.app/images/unknown.png"

    def prepare(self):
        EmailConfiguration = self.old_state.apps.get_model(
            "tapir_mail", "EmailConfiguration"
        )
        EmailConfigurationVersion = self.old_state.apps.get_model(
            "tapir_mail", "EmailConfigurationVersion"
        )
        EmailTemplate = self.old_state.apps.get_model("tapir_mail", "EmailTemplate")

        EmailConfigurationVersion.objects.create(
            id="version",
            email_configuration=EmailConfiguration.objects.create(name="config"),
            content=f'<mj-social-element src="{self.FACEBOOK_URL}" /><mj-image src="{self.UNKNOWN_URL}" />',
        )
        EmailTemplate.objects.create(
            id="template",
            name="template",
            content=f'<mj-social-element src="{self.FACEBOOK_URL}" />',
        )

    def test_forward(self):
        self.assertEqual(
            '<mj-social-element src="https://tapir.example.com/static/easy_email_images/facebook.png" />'
            f'<mj-image src="{self.UNKNOWN_URL}" />',
            self.new_state.apps.get_model("tapir_mail", "EmailConfigurationVersion")
            .objects.get(id="version")
            .content,
        )
        self.assertEqual(
            '<mj-social-element src="https://tapir.example.com/static/easy_email_images/facebook.png" />',
            self.new_state.apps.get_model("tapir_mail", "EmailTemplate")
            .objects.get(id="template")
            .content,
        )
