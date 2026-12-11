from collections import Counter

from django.apps import AppConfig, apps
from django.db import models
from django.db.models import signals

# Model signals that run code when an object is saved or deleted
TRACKED_SIGNALS = {
    "pre_save": signals.pre_save,
    "post_save": signals.post_save,
    "pre_delete": signals.pre_delete,
    "post_delete": signals.post_delete,
}
TRACKED_METHOD_OVERRIDES = ["save", "delete"]


class DataModelIntrospector:
    """Reads the structure of the Django models: apps, relations, triggers and the
    timestamps that Django sets automatically. The diagram and page builders only format
    what this class finds."""

    @staticmethod
    def get_app_configs(app_labels: list[str]) -> list[AppConfig]:
        if app_labels:
            return [apps.get_app_config(app_label) for app_label in app_labels]
        return sorted(
            [
                app_config
                for app_config in apps.get_app_configs()
                if app_config.name.startswith("tapir.")
                and len(list(app_config.get_models())) > 0
            ],
            key=lambda app_config: app_config.label,
        )

    @staticmethod
    def get_sorted_models(app_config: AppConfig) -> list[type[models.Model]]:
        return sorted(app_config.get_models(), key=lambda model: model.__name__)

    @staticmethod
    def get_relations(model: type[models.Model]) -> list[models.Field]:
        return [
            field
            for field in model._meta.local_fields + model._meta.local_many_to_many
            if field.is_relation
        ]

    @classmethod
    def get_cross_app_relations(
        cls, app_configs: list[AppConfig]
    ) -> list[tuple[type[models.Model], models.Field]]:
        """Returns (model, field) pairs for the relations from a model of one of the given
        apps to a model of another of the given apps."""
        app_labels = {app_config.label for app_config in app_configs}
        relations = []
        for app_config in app_configs:
            for model in cls.get_sorted_models(app_config):
                for field in cls.get_relations(model):
                    target_app_label = field.related_model._meta.app_label
                    if target_app_label != app_config.label and (
                        target_app_label in app_labels
                    ):
                        relations.append((model, field))
        return relations

    @staticmethod
    def get_incoming_relations(
        model: type[models.Model],
    ) -> list[tuple[type[models.Model], models.Field]]:
        """Returns (source model, field) pairs for the relations from any model, Tapir or
        not, that point to this model itself (not to one of its parents). Includes the
        relations hidden with related_name="+", their on_delete applies all the same,
        but not the tables that Django creates for many-to-many fields."""
        relations = [
            (relation.related_model, relation.field)
            for relation in model._meta.get_fields(
                include_parents=False, include_hidden=True
            )
            if relation.auto_created
            and not relation.concrete
            and relation.is_relation
            and not relation.related_model._meta.auto_created
        ]
        return sorted(
            relations,
            key=lambda relation: (
                relation[0]._meta.app_label,
                relation[0].__name__,
                relation[1].name,
            ),
        )

    @classmethod
    def count_cross_app_relations(
        cls, app_configs: list[AppConfig]
    ) -> dict[tuple[str, str], Counter]:
        """Returns, per (source app, target app) pair, how many relations of each kind
        point from one to the other."""
        counts: dict[tuple[str, str], Counter] = {}
        for model, field in cls.get_cross_app_relations(app_configs):
            app_pair = (model._meta.app_label, field.related_model._meta.app_label)
            counts.setdefault(app_pair, Counter())[cls.get_relation_kind(field)] += 1
        return counts

    @staticmethod
    def get_triggers(model: type[models.Model]) -> list[tuple[str, str]]:
        """Returns (trigger, handler) pairs: signal receivers registered for this model and
        save/delete methods that the model class itself overrides."""
        triggers = []
        for signal_name, signal in TRACKED_SIGNALS.items():
            # Django returns the sync and the async receivers separately
            sync_receivers, async_receivers = signal._live_receivers(model)
            for receiver in sync_receivers + async_receivers:
                triggers.append(
                    (signal_name, f"{receiver.__module__}.{receiver.__qualname__}")
                )
        for method_name in TRACKED_METHOD_OVERRIDES:
            if method_name in model.__dict__:
                triggers.append(
                    (method_name, f"{model.__module__}.{model.__name__}.{method_name}")
                )
        return triggers

    @staticmethod
    def get_timestamp_trigger(field: models.Field) -> str | None:
        # auto_now_add: set when the object is created, auto_now: set on every save
        if getattr(field, "auto_now_add", False):
            return "auto_now_add"
        if getattr(field, "auto_now", False):
            return "auto_now"
        return None

    @classmethod
    def count_timestamp_fields(cls, app_configs: list[AppConfig]) -> dict[str, Counter]:
        """Returns, per timestamp trigger, how many models have a field of each name."""
        counts: dict[str, Counter] = {}
        for app_config in app_configs:
            for model in cls.get_sorted_models(app_config):
                for field in model._meta.local_fields:
                    timestamp_trigger = cls.get_timestamp_trigger(field)
                    if timestamp_trigger:
                        counts.setdefault(timestamp_trigger, Counter())[field.name] += 1
        return counts

    @staticmethod
    def is_parent_link(field: models.Field) -> bool:
        return getattr(field.remote_field, "parent_link", False)

    @classmethod
    def get_relation_kind(cls, field: models.Field) -> str:
        if cls.is_parent_link(field):
            return "inherits"
        if field.many_to_many:
            return "M2M"
        return field.remote_field.on_delete.__name__

    @staticmethod
    def get_relation_label(field: models.Field) -> str:
        if field.many_to_many:
            return field.name
        return f"{field.name} {field.remote_field.on_delete.__name__}"
