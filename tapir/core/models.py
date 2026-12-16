from functools import partial

from django.db import models
from nanoid import generate

from tapir.core.mailman_templates.mailman_template_info import MAILMAN_TEMPLATE_INFOS

ID_LENGTH = 10


def generate_id():
    return generate(size=ID_LENGTH)


class TapirModel(models.Model):
    id = models.CharField(
        "ID",
        max_length=ID_LENGTH,
        unique=True,
        primary_key=True,
        default=partial(generate_id),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class DatabaseWriteTest(TapirModel):
    # This class is only used by TapirHealthStatusProvider to check that the DB can be read and written to
    pass


class MailingListTemplate(TapirModel):
    template_name = models.CharField(
        max_length=64,
        choices=[
            (template_name.value, info.label)
            for template_name, info in MAILMAN_TEMPLATE_INFOS.items()
        ],
    )
    # null means the instance-wide override
    list_id = models.CharField(max_length=255, null=True)
    text = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["template_name", "list_id"],
                nulls_distinct=False,
                name="unique_mailing_list_template_per_list",
            )
        ]


class SidebarLinkGroup:
    name: str

    def __init__(self, name: str):
        self.name = name
        self.links = []

    def add_link(
        self,
        display_name: str,
        material_icon: str,
        url: str,
        html_id="",
        notification_count: int = None,
        section_urls: list | None = None,
    ):
        self.links.append(
            {
                "url": url,
                "section_urls": section_urls or [url],
                "display_name": display_name,
                "material_icon": material_icon,
                "html_id": html_id,
                "notification_count": notification_count,
            }
        )
