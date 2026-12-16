from django import template
from django.conf import settings
from django.core.handlers.wsgi import WSGIRequest
from django.core.paginator import Paginator
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

from tapir.bidding_round.services.bidding_round_view_service import (
    BiddingRoundViewService,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.core.models import SidebarLinkGroup
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    UnconfirmedChangesProvider,
)
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import (
    WaitingListEntry,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import is_debug_instance, legal_status_is_association

register = template.Library()


@register.simple_tag
def tapir_version():
    return settings.TAPIR_VERSION


@register.inclusion_tag("core/sidebar_links.html", takes_context=True)
def sidebar_links(context):
    groups = get_sidebar_link_groups(context["request"], cache=context.get("cache", {}))

    for group in groups:
        for link in group.links:
            link["is_active"] = any(
                is_path_in_section(path=context["request"].path, section_url=url)
                for url in link["section_urls"]
            )

    context["sidebar_link_groups"] = groups

    return context


def is_path_in_section(path: str, section_url: str) -> bool:
    section_url = str(section_url)
    return path == section_url or path.startswith(section_url.rstrip("/") + "/")


def get_sidebar_link_groups(request, cache: dict):
    groups = []

    if request.user.has_perm(Permission.Coop.VIEW):
        add_admin_links(groups, request, cache=cache)

    return groups


def add_bidding_round_link(admin_group, request, cache: dict):
    if not request.user.has_perm(Permission.Coop.MANAGE):
        return
    if not BiddingRoundViewService.is_feature_flag_enabled(cache):
        return
    admin_group.add_link(
        display_name=_("Beitragsrunden"),
        material_icon="gavel",
        url=reverse_lazy("bidding_rounds:bidding_rounds_config"),
    )


def add_admin_links(groups, request, cache: dict):
    admin_group = _build_administration_group(request, cache=cache)

    if request.user.has_perm(Permission.Accounts.VIEW):
        groups.append(_build_members_group(request, cache))

    if request.user.has_perm(Permission.Coop.MANAGE) and settings.BAKERY_ENABLED:
        groups.append(_build_bakery_group())

    groups.append(admin_group)
    groups.append(_build_debug_group())


def _build_debug_group() -> SidebarLinkGroup:
    debug_group = SidebarLinkGroup(name=_("Debug"))
    debug_group.add_link(
        display_name=_("Exportierte Dateien"),
        material_icon="attach_file",
        url=reverse_lazy("wirgarten:exported_files_list"),
    )
    debug_group.add_link(
        display_name=_("Geplante Tasks"),
        material_icon="pending_actions",
        url=reverse_lazy("wirgarten:scheduled_tasks"),
    )
    debug_group.add_link(
        display_name=_("Jobs"),
        material_icon="event_repeat",
        url=reverse_lazy("wirgarten:jobs"),
    )
    if is_debug_instance():
        debug_group.add_link(
            display_name=_("Test data"),
            material_icon="reset_wrench",
            url=reverse_lazy("utils:reset_test_data"),
        )
    return debug_group


def _build_administration_group(request, cache: dict) -> SidebarLinkGroup:
    admin_group = SidebarLinkGroup(name=_("Administration"))
    admin_group.add_link(
        display_name=_("Dashboard"),
        material_icon="dashboard",
        url=reverse_lazy("wirgarten:admin_dashboard"),
    )
    if settings.ENABLE_JASMIN:
        admin_group.add_link(
            display_name=_("Kommissionierung"),
            material_icon="package_2",
            url=reverse_lazy("jasmin"),
        )
    _add_configuration_links(admin_group, request, cache=cache)
    if request.user.has_perm(Permission.Products.VIEW):
        admin_group.add_link(
            display_name=_("Vertragsperiode & Produktanteile"),
            material_icon="agriculture",
            url=reverse_lazy("wirgarten:product"),
        )
    if request.user.has_perm(Permission.Coop.VIEW):
        admin_group.add_link(
            display_name=_("Abholorte"),
            material_icon="add_location_alt",
            url=reverse_lazy("wirgarten:pickup_locations"),
        )

    add_bidding_round_link(admin_group, request, cache)
    _add_mail_links(admin_group, request)
    _add_payments_links(admin_group, request, cache=cache)
    _add_export_links(admin_group, request)
    return admin_group


def _add_configuration_links(group, request, cache: dict):
    if request.user.has_perm(Permission.Coop.MANAGE):
        group.add_link(
            display_name=_("Konfiguration"),
            material_icon="settings",
            url=reverse_lazy("configuration:parameters"),
        )
    if (
        request.user.has_perm(Permission.Coop.MANAGE)
        and legal_status_is_association(cache=cache)
        and get_parameter_value(
            key=ParameterKeys.ASSOCIATIONS_ENABLE_ASSOCIATION_MEMBERSHIPS, cache=cache
        )
    ):
        group.add_link(
            display_name=_("Vereinsmitgliedschaften"),
            material_icon="id_card",
            url=reverse_lazy("associations:association_memberships_config"),
        )


def _add_mail_links(group, request):
    if request.user.has_perm(Permission.Email.MANAGE):
        group.add_link(
            display_name=_("E-Mail"),
            material_icon="email",
            url=reverse_lazy("mail_ui"),
        )
    if settings.MAILING_LISTS_ENABLED:
        group.add_link(
            display_name=_("Mailing-Listen"),
            material_icon="mail_asterisk",
            url=reverse_lazy("core:mailing_lists"),
        )


def _add_payments_links(group, request, cache: dict):
    if request.user.has_perm(Permission.Accounts.VIEW):
        return
    # A payments user who cannot see the member area finds the money section here instead of
    # in the members group (see add_money_links).
    add_money_links(group=group, request=request, cache=cache)


def _add_export_links(group, request):
    if not request.user.has_perm(Permission.Coop.MANAGE):
        return
    group.add_link(
        display_name=_("CSV-Exports"),
        material_icon="csv",
        url=reverse_lazy("generic_exports:csv_export_editor"),
    )
    group.add_link(
        display_name=_("PDF-Exports"),
        material_icon="picture_as_pdf",
        url=reverse_lazy("generic_exports:pdf_export_editor"),
    )


def _build_members_group(request, cache: dict) -> SidebarLinkGroup:
    members_group = SidebarLinkGroup(name=_("Mitglieder"))
    members_group.add_link(
        display_name=(_("Mitglieder")),
        material_icon="groups",
        url=reverse_lazy("wirgarten:member_list"),
    )

    members_group.add_link(
        display_name=_("Verträge"),
        material_icon="contract",
        url=reverse_lazy("wirgarten:subscription_list"),
    )

    members_group.add_link(
        display_name=_("Zeichn. und Künd."),
        material_icon="contract_edit",
        url=reverse_lazy("wirgarten:contract_updates"),
        notification_count=UnconfirmedChangesProvider.get_number_of_members_with_pending_changes(),
    )
    add_money_links(group=members_group, request=request, cache=cache)

    waitlist_entries = WaitingListEntry.objects.count()
    members_group.add_link(
        display_name=_("Warteliste"),
        material_icon="pending_actions",
        url=reverse_lazy("waiting_list:list"),
        notification_count=waitlist_entries,
    )
    return members_group


def _build_bakery_group() -> SidebarLinkGroup:
    bakery_group = SidebarLinkGroup(name=_("Bäckerei"))

    bakery_group.add_link(
        display_name=_("Wochenplan Brote"),
        material_icon="calendar_view_month",
        url=reverse_lazy("bakery:weekly-plan-breads"),
    )

    bakery_group.add_link(
        display_name=_("Berichte"),
        material_icon="download",
        url=reverse_lazy("bakery:reports"),
    )
    bakery_group.add_link(
        display_name=_("Zutaten & Labels & Brote"),
        material_icon="bakery_dining",
        url=reverse_lazy("bakery:ingredients-labels-breads"),
    )
    return bakery_group


def get_finance_tabs(request, cache: dict) -> list[dict]:
    """The tabs of the "Finanzen" section, in the order the money flows: payments, the invoices
    built from them, the bank export and the reconciliation that puts invoices and money side by
    side."""
    if not request.user.has_perm(Permission.Payments.VIEW):
        return []
    invoices_enabled = settings.INVOICE_MODULE_ENABLED and get_parameter_value(
        key=ParameterKeys.INVOICE_ENABLED, cache=cache
    )
    tabs = [
        {
            "display_name": _("Zahlungen"),
            "material_icon": "payments",
            "url": reverse_lazy("payments:payment_list"),
        }
    ]
    if invoices_enabled:
        tabs.append(
            {
                "display_name": _("Rechnungen"),
                "material_icon": "receipt_long",
                "url": reverse_lazy("invoice:invoice_admin_list"),
            }
        )
    tabs.append(
        {
            "display_name": _("Bank-Export"),
            "material_icon": "euro",
            "url": reverse_lazy("payments:payment_transaction_list"),
        }
    )
    if invoices_enabled and get_parameter_value(
        key=ParameterKeys.INVOICE_RECONCILIATION_ENABLED, cache=cache
    ):
        tabs.append(
            {
                "display_name": _("Zahlungskontrolle"),
                "material_icon": "balance",
                "url": reverse_lazy("invoice:invoice_reconciliation"),
            }
        )
    return tabs


def add_money_links(group, request, cache: dict):
    """One sidebar entry for all money lists; the lists themselves are tabs (see finance_tabs)."""
    tabs = get_finance_tabs(request=request, cache=cache)
    if not tabs:
        return
    group.add_link(
        display_name=_("Finanzen"),
        material_icon="account_balance_wallet",
        url=tabs[0]["url"],
        section_urls=[tab["url"] for tab in tabs],
    )


@register.inclusion_tag("core/tags/finance_tabs.html", takes_context=True)
def finance_tabs(context):
    request = context["request"]
    tabs = get_finance_tabs(request=request, cache=context.get("cache", {}))
    matching_urls = [
        str(tab["url"])
        for tab in tabs
        if is_path_in_section(path=request.path, section_url=tab["url"])
    ]
    # The reconciliation lives below the invoice list, so the longest match is the active tab.
    active_url = max(matching_urls, key=len, default=None)
    for tab in tabs:
        tab["is_active"] = str(tab["url"]) == active_url
    return {"finance_tabs": tabs if len(tabs) > 1 else []}


@register.inclusion_tag(
    "core/tags/javascript_environment_variables.html", takes_context=True
)
def javascript_environment_variables(context):
    request: WSGIRequest = context["request"]
    api_root = f"{'https' if request.is_secure() else 'http'}://{request.get_host()}"
    if request.get_host() == "localhost":
        api_root = f"{api_root}:8000"

    return {
        "env_vars": {
            "REACT_APP_API_ROOT": api_root,
        },
    }


@register.simple_tag
def get_proper_elided_page_range(p, number):
    paginator = Paginator(p.object_list, p.per_page)
    return paginator.get_elided_page_range(number=number)


@register.simple_tag
def base_url():
    return settings.SITE_URL
