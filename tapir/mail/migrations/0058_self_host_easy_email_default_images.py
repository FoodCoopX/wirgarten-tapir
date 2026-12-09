from django.apps.registry import Apps
from django.conf import settings
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

EASY_EMAIL_IMAGES_URL = "https://easy-email-m-ryan.vercel.app/images/"
SELF_HOSTED_FILE_BY_EASY_EMAIL_FILE = {
    "acbae5eb-efa4-4eb6-866c-f421e740b713-ad3c92b1-9cdb-4a7b-aad3-75ad809db8a3.png": "facebook.png",
    "3c505a1b-575a-40fb-83c1-6c4a11a6d478-9e466e35-af9e-406a-b4cc-b86f9d0b0419.png": "facebook.png",
    "98520d6c-5cef-449e-bcbf-6316ccec2088-e8780361-0deb-4896-895e-e690c886cdf0.png": "google.png",
    "7f98eeec-9422-48b5-9b57-939a24418b92-a6346a63-b393-49c2-9911-ee1a9a1ffd02.png": "google.png",
    "b064f705-34ba-4400-975e-9dd0cec21c30-cc9aa158-56bd-4bf1-b532-72390d25c864.png": "twitter.png",
    "a7f5ae44-418b-40e1-b8a5-8162cf8bbd87-156cc8dd-3a19-4638-8c26-e28783e50952.png": "twitter.png",
    "06ca521d-9728-4de6-a709-1b75a828bfc3-2a9b1224-3d71-43b8-b52f-e7cdcdc9107b.png": "placeholder.png",
}


def self_host_easy_email_default_images(
    apps: Apps, schema_editor: BaseDatabaseSchemaEditor
):
    for model_name in ["EmailConfigurationVersion", "EmailTemplate"]:
        model = apps.get_model("tapir_mail", model_name)
        objects = list(model.objects.filter(content__contains=EASY_EMAIL_IMAGES_URL))
        for obj in objects:
            for (
                easy_email_file,
                self_hosted_file,
            ) in SELF_HOSTED_FILE_BY_EASY_EMAIL_FILE.items():
                obj.content = obj.content.replace(
                    EASY_EMAIL_IMAGES_URL + easy_email_file,
                    f"{settings.SITE_URL}/static/easy_email_images/{self_hosted_file}",
                )
        model.objects.bulk_update(objects, ["content"])


class Migration(migrations.Migration):

    dependencies = [
        ("tapir_mail", "0057_unique_external_recipient_email"),
    ]

    operations = [
        migrations.RunPython(
            self_host_easy_email_default_images, migrations.RunPython.noop
        ),
    ]
