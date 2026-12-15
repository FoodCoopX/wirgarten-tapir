from django.db import models


class DataModelDocsUrlBuilder:
    """URLs of the data model pages on the documentation site, where MkDocs builds each page
    into its own directory (docs/dev/data_model/wirgarten.md -> dev/data_model/wirgarten/).

    The Markdown links of the pages work on GitHub and MkDocs alike, because MkDocs rewrites
    them. Links inside Mermaid diagrams are not rewritten, so they point to the built pages
    directly. GitHub ignores links in diagrams."""

    @staticmethod
    def build_app_url(app_label: str, from_app_page: bool) -> str:
        prefix = "../" if from_app_page else ""
        return f"{prefix}{app_label}/"

    @classmethod
    def build_model_url(
        cls,
        model: type[models.Model],
        current_app_label: str | None,
        documented_app_labels: set[str],
    ) -> str | None:
        """current_app_label: the app of the page that links, None for the index page.
        Returns None if the model's app has no page."""
        app_label = model._meta.app_label
        anchor = model.__name__.lower()
        if app_label == current_app_label:
            return f"#{anchor}"
        if app_label not in documented_app_labels:
            return None
        app_url = cls.build_app_url(
            app_label, from_app_page=current_app_label is not None
        )
        return f"{app_url}#{anchor}"
