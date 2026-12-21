from typing import Callable

from django.conf import settings
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from tapir.mail.models import MailCategory, StaticSegment, StaticSegmentRecipient
from tapir.mail.services.segment import register_base_segment
from tapir.mail.services.token import register_tokens
from tapir.mail.services.triggers import register_trigger
from tapir.mail.triggers.transactional_trigger import TransactionalTrigger

from tapir.associations.mail_tokens import ASSOCIATION_DEPOSIT_MAIL_TOKENS
from tapir.bakery.services.bread_mail_token_service import BreadMailTokenService
from tapir.configuration.parameter import get_parameter_value
from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.core.services.member_mail_token_service import MemberMailTokenService
from tapir.core.services.organisation_entry_date_annotator import (
    OrganisationEntryDateAnnotator,
)
from tapir.core.services.subscription_management_link_provider import (
    SubscriptionManagementLinkProvider,
)
from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.pickup_locations.services.pickup_location_mail_token_service import (
    PickupLocationMailTokenService,
)
from tapir.subscriptions.services.order_confirmation_mail_token_builder import (
    OrderConfirmationMailTokenBuilder,
)
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.models import WaitingListEntry, Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.triggers.onboarding_trigger import OnboardingTrigger
from tapir.wirgarten.utils import (
    get_today,
    legal_status_is_cooperative,
    legal_status_is_company,
)

TOKENS_SOLIDARITY_CONTRIBUTION = {
    "Solidarbeitrag - Betrag": "solidarity_contribution_amount",
    "Solidarbeitrag - Startdatum": "solidarity_contribution_start_date",
}

TOKENS_COOP_ENTRY = {
    "Anzahl der gezeichneten Genossenschaftsanteile": "number_of_coop_shares",
    "Wert Genossenschaftsanteil": "price_of_a_coop_share",
    "Gesamtwert der gezeichneten Genossenschaftsanteile": "total_cost",
    "Zahlungsweise der Genossenschaftsanteile": "coop_shares_payment_method",
    "Beitrittsdatum Geno/Verein": "membership_start_date",
    "Vereinsmitgliedschaft - Monatspreis": "membership_monthly_price",
}

TOKENS_ORDER_PAYMENT = {
    "Gesamtbetrag monatlich": "monthly_total",
    "Abbuchungsrhythmus": "payment_rhythm",
}

TOKEN_FIRST_PICKUP_DATE = "Erste Abholung am"


class SegmentGroups:
    GENERAL = "Allgemein"
    CONTRACTS = "Verträge"
    DELIVERIES = "Lieferungen"
    PICKUP_LOCATIONS = "Abholorte"


class Segments:
    ALL_USERS = "Alle Benutzer"
    COOP_MEMBERS = "Geno-Mitglieder"
    NON_COOP_MEMBERS = "Nicht Geno-Mitglieder"
    WITH_ACTIVE_SUBSCRIPTION = "Mit laufendem Vertrag (alle Produkte)"
    WITHOUT_ACTIVE_SUBSCRIPTION = "Ohne laufenden Vertrag (alle Produkte)"
    WITH_DELIVERY_THIS_WEEK = "Alle mit Lieferung diese Woche"
    WITH_DELIVERY_NEXT_WEEK = "Alle mit Lieferung nächste Woche"
    MEMBERS_WITH_CONTRACT_SINCE_MORE_THAN_ONE_YEAR_BUT_NO = (
        "Mit Vertrag über einem Jahr aber kein Geno-Anteil"
    )
    ASSOCIATION_MEMBERS = "Vereinsmitglieder"
    NON_ASSOCIATION_MEMBERS = "Keine Vereinsmitglieder"


def configure_mail_module():
    base = Member.objects.all()
    register_base_segment(base)

    _register_tokens()
    _register_triggers()


def _register_tokens():
    bakery_tokens = (
        {
            "Brote der Woche": BreadMailTokenService.breads_this_week,
            "Brote der nächsten Woche": BreadMailTokenService.breads_next_week,
        }
        if settings.BAKERY_ENABLED
        else {}
    )
    register_tokens(
        user_tokens={
            "Vorname": "first_name",
            "Nachname": "last_name",
            "Email": "email",
            "Abholort": PickupLocationMailTokenService.pickup_location_name_or_empty,
            "Mitglieds-Nr": "member_no",
            "Kontoempfänger": "account_owner",
            "IBAN": "iban",
            "Ernteanteilsgrößen": MemberMailTokenService.get_base_subscriptions_text,
        },
        general_tokens={
            "WirGarten Standort": lambda cache: get_parameter_value(
                ParameterKeys.SITE_NAME, cache=cache
            ),
            "Admin Name": lambda cache: get_parameter_value(
                ParameterKeys.SITE_ADMIN_NAME, cache=cache
            ),
            "Admin Email": lambda cache: get_parameter_value(
                ParameterKeys.SITE_ADMIN_EMAIL, cache=cache
            ),
            "Admin Telefonnr": lambda cache: get_parameter_value(
                ParameterKeys.SITE_ADMIN_TELEPHONE, cache=cache
            ),
            "Admin Image": lambda cache: get_parameter_value(
                ParameterKeys.SITE_ADMIN_IMAGE, cache=cache
            ),
            "Kontakt Email": lambda cache: get_parameter_value(
                ParameterKeys.SITE_EMAIL, cache=cache
            ),
            "Datenschutzerklärung Link": lambda cache: get_parameter_value(
                ParameterKeys.SITE_PRIVACY_LINK, cache=cache
            ),
            "Mitglieder-FAQ Link": lambda cache: get_parameter_value(
                ParameterKeys.SITE_FAQ_LINK, cache=cache
            ),
            "Allgemeines FAQ Link": lambda cache: get_parameter_value(
                ParameterKeys.SITE_GENERAL_FAQ_LINK, cache=cache
            ),
            "Satzung Link": lambda cache: get_parameter_value(
                ParameterKeys.COOP_STATUTE_LINK, cache=cache
            ),
            "Infos zur Genossenschaft": lambda cache: get_parameter_value(
                ParameterKeys.COOP_INFO_LINK, cache=cache
            ),
            "Jahr (aktuell)": lambda cache: get_today(cache=cache).year,
            "Jahr (nächstes)": lambda cache: get_today(cache=cache).year + 1,
            "Jahr (übernächstes)": lambda cache: get_today(cache=cache).year + 2,
        },
        dynamic_tokens={
            "Mitglied - Beitrittsdatum": OrganisationEntryDateAnnotator.get_organisation_entry_date,
            "Mitglied - Post-Adresse": MemberMailTokenService.get_post_address,
            "Verteilstation - Name": PickupLocationMailTokenService.pickup_location_name,
            "Verteilstation - Adresse": PickupLocationMailTokenService.pickup_location_address,
            "Verteilstation - Zugangscode": PickupLocationMailTokenService.pickup_location_access_code,
            "Verteilstation - Messenger-Gruppe": PickupLocationMailTokenService.pickup_location_messenger_group_link,
            "Verteilstation - Kontaktname": PickupLocationMailTokenService.pickup_location_contact_name,
            "Verteilstation - Photo-Link": PickupLocationMailTokenService.pickup_location_photo_link,
            "Verteilstation - Zusatzinfos": PickupLocationMailTokenService.pickup_location_info,
            "Verteilstation - Abholzeiten": PickupLocationMailTokenService.pickup_location_opening_times,
            SubscriptionManagementLinkProvider.TOKEN_NAME: SubscriptionManagementLinkProvider.get_link_for_recipient,
            TOKEN_FIRST_PICKUP_DATE: OrderConfirmationMailTokenBuilder.get_first_pickup_date_for_recipient,
            "Nächster Einzug - Datum": MemberPaymentMailTokenService.get_next_debit_date,
            "Wiederkehrender Betrag": MemberPaymentMailTokenService.get_regular_recurring_amount,
            "Einmaliger Betrag": MemberPaymentMailTokenService.get_one_time_amount,
            "Mandatsreferenz": MemberPaymentMailTokenService.get_mandate_reference,
            **bakery_tokens,
        },
    )


def _register_triggers():
    register_transactional_trigger(
        name="BestellWizard: Mitgliedschaft + Ernteanteile",
        key=Events.REGISTER_MEMBERSHIP_AND_SUBSCRIPTION,
        tokens={
            "Vertragsliste": "contract_list",
            "Vertragsstart": "contract_start_date",
            "Vertragsende": "contract_end_date",
            TOKEN_FIRST_PICKUP_DATE: "first_pickup_date",
        }
        | TOKENS_ORDER_PAYMENT
        | TOKENS_COOP_ENTRY
        | TOKENS_SOLIDARITY_CONTRIBUTION
        | ASSOCIATION_DEPOSIT_MAIL_TOKENS,
        required=True,
    )
    register_transactional_trigger(
        name="BestellWizard: Ernteanteile ohne Geno-Anteile",
        key=Events.REGISTER_SUBSCRIPTION_WITHOUT_COOP_SHARES,
        tokens={
            "Vertragsliste": "contract_list",
            "Vertragsstart": "contract_start_date",
            "Vertragsende": "contract_end_date",
            TOKEN_FIRST_PICKUP_DATE: "first_pickup_date",
        }
        | TOKENS_ORDER_PAYMENT
        | TOKENS_SOLIDARITY_CONTRIBUTION,
        required=lambda cache: legal_status_is_cooperative(cache=cache)
        and get_parameter_value(
            ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES, cache=cache
        ),
    )
    register_transactional_trigger(
        name="BestellWizard: Nur Geno-/Vereinsmitgliedschaft",
        key=Events.REGISTER_MEMBERSHIP_ONLY,
        tokens=TOKENS_ORDER_PAYMENT
        | TOKENS_COOP_ENTRY
        | TOKENS_SOLIDARITY_CONTRIBUTION
        | ASSOCIATION_DEPOSIT_MAIL_TOKENS,
        required=lambda cache: not legal_status_is_company(cache=cache),
    )
    register_transactional_trigger(
        name="Vertragsänderungen im Mitgliederbereich",
        key=Events.MEMBERAREA_CHANGE_CONTRACT,
        tokens={
            "Vertragsliste": "contract_list",
            "Vertragsstart": "contract_start_date",
            "Vertragsende": "contract_end_date",
            "Änderung gültig ab": "change_valid_from",
            TOKEN_FIRST_PICKUP_DATE: "first_pickup_date",
        },
        required=True,
    )
    TransactionalTrigger.register_action(
        "Mitgliedsdatenänderungen", Events.MEMBERAREA_CHANGE_DATA
    )
    register_transactional_trigger(
        name="Abholortänderung",
        key=Events.MEMBERAREA_CHANGE_PICKUP_LOCATION,
        tokens={
            "Neuer Abholort": "pickup_location",
            "Gültig ab": "pickup_location_start_date",
            "Neuer Abholort - Adresse": "address",
            "Neuer Abholort - Zugangscode": "access_code",
            "Neuer Abholort - Messenger-Gruppe": "messenger_group_link",
            "Neuer Abholort - Kontaktname": "contact_name",
            "Neuer Abholort - Photo-Link": "photo_link",
            "Neuer Abholort - Zusatzinfos": "infos",
            "Neuer Abholort - Abholzeiten": "opening_times",
        },
        required=True,
    )

    register_transactional_trigger(
        name="Email-Änderung: Bestätigung anfordern",
        key=Events.MEMBERAREA_CHANGE_EMAIL_INITIATE,
        tokens={"Bestätigungslink": "verify_link"},
        required=True,
    )

    register_transactional_trigger(
        "Email-Änderung: Hinweis an neue Email die alte Adresse zu lesen",
        Events.MEMBERAREA_CHANGE_EMAIL_HINT,
        required=True,
    )

    register_transactional_trigger(
        name="Email-Änderung: Erfolg",
        key=Events.MEMBERAREA_CHANGE_EMAIL_SUCCESS,
        required=True,
    )

    register_transactional_trigger(
        name="Kündigung in der Probezeit",
        key=Events.TRIAL_CANCELLATION,
        tokens={
            "Vertragsliste": "contract_list",
            "Vertragsende": "contract_end_date",
            "Letzte Abholung am": "last_pickup_date",
        },
        required=lambda cache: get_parameter_value(
            ParameterKeys.TRIAL_PERIOD_ENABLED, cache=cache
        ),
    )
    register_transactional_trigger(
        name="Vertrag nicht verlängert",
        key=Events.CONTRACT_NOT_RENEWED,
        required=lambda cache: not get_parameter_value(
            ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
        ),
    )
    register_transactional_trigger(
        name="Vertrag gekündigt",
        key=Events.CONTRACT_CANCELLED,
        tokens={
            "Vertragsliste": "contract_list",
            "Vertragsende": "contract_end_date",
            "Letzte Abholung am": "last_pickup_date",
        },
        required=True,
    )
    register_transactional_trigger(
        name="Beitritt zur Genossenschaft",
        key=Events.MEMBERSHIP_ENTRY,
        tokens={
            "Anzahl gezeichnete Geschäftsanteile": "number_of_coop_shares",
            "Wert Geno-Anteil": "price_of_a_share",
            "Gesamtwert der gezeichneten Geschäftsanteile": "price_of_all_shares",
            "Beitrittsdatum Genossenschaft": "membership_start_date",
        },
        required=lambda cache: legal_status_is_cooperative(cache=cache),
    )

    register_transactional_trigger(
        name="Vertrags-/Lieferende",
        key=Events.FINAL_PICKUP,
        tokens={"Vertragsliste": "contract_list"},
        required=True,
    )

    register_trigger(OnboardingTrigger)

    register_transactional_trigger(
        name="Bestätigung Eintrag Warteliste",
        key=Events.CONFIRMATION_REGISTRATION_IN_WAITING_LIST,
        tokens={
            "Vertragsliste": "contract_list",
            "Verteilstation Wünsche": "pickup_location_list",
            "Gewünschtes Startdatum": "desired_start_date",
        },
        required=True,
    )

    register_transactional_trigger(
        name="Warteliste Wunsch Link",
        key=Events.WAITING_LIST_WISH_CAN_BE_ORDERED,
        tokens={
            "Link zu Bestellwizard": "link",
        },
        required=True,
    )

    register_transactional_trigger(
        name="Bestellung durch Warteliste-Link abgeschlossen",
        key=Events.WAITING_LIST_ORDER_CONFIRMATION,
        tokens={
            "Vertragsliste": "contract_list",
            "Vertragsstart": "contract_start_date",
            "Vertragsende": "contract_end_date",
            TOKEN_FIRST_PICKUP_DATE: "first_pickup_date",
        }
        | TOKENS_ORDER_PAYMENT
        | TOKENS_COOP_ENTRY
        | TOKENS_SOLIDARITY_CONTRIBUTION
        | ASSOCIATION_DEPOSIT_MAIL_TOKENS,
        required=True,
    )

    register_transactional_trigger(
        name="Bestellung vom Admin bestätigt",
        key=Events.ORDER_CONFIRMED_BY_ADMIN,
        tokens={
            "Vertragsliste": "contract_list",
            "Anzahl an GenoAnteile": "number_of_coop_shares",
        }
        | TOKENS_SOLIDARITY_CONTRIBUTION,
        required=True,
    )

    register_transactional_trigger(
        name="Bestellung widerrufen",
        key=Events.ORDER_REVOKED,
        tokens={
            "Vertragsliste": "contract_list",
            "Anzahl an GenoAnteile": "number_of_coop_shares",
        }
        | TOKENS_SOLIDARITY_CONTRIBUTION,
        required=True,
    )

    register_transactional_trigger(
        name="Extra Mail-Adresse muss bestätigt werden",
        key=Events.EXTRA_MAIL_CONFIRMATION,
        tokens={
            "Bestätigungslink": "confirmation_link",
            "Haupt-Mail-Adresse": "main_mail_address",
        },
        required=lambda cache: get_parameter_value(
            ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES, cache=cache
        ),
    )

    register_transactional_trigger(
        name="Link zur Verwaltung der Mail-Abos",
        key=Events.SUBSCRIPTION_MANAGEMENT_LINK,
        tokens={
            "Verwaltungslink": "management_link",
            "Gültigkeit": "validity",
        },
        required=lambda cache: get_parameter_value(
            ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES, cache=cache
        )
        or MailCategory.objects.filter(available_for_external_recipients=True).exists(),
    )

    register_transactional_trigger(
        name="Eintragung von Kündigung von Geno-Anteilen",
        key=Events.CANCELLATION_OF_COOP_SHARES,
        tokens={
            "Kündigungsdatum": "date_where_the_cancellation_was_triggered",
            "Wirksamkeitsdatum": "date_where_the_cancellation_is_active",
            "Anzahl der gekündigten Geno-Anteile": "number_of_cancelled_shares",
            "Wert eines Geno-Anteils": "value_of_a_single_share",
            "Gesamtwert gekündigte Geno-Anteile": "value_of_all_cancelled_shares",
        },
        required=lambda cache: legal_status_is_cooperative(cache=cache),
    )

    register_transactional_trigger(
        name="Zeichnung von Geno-Anteile bei bestehendes Mitglied",
        key=Events.EXISTING_MEMBER_BUYS_COOP_SHARES,
        tokens={
            "Anzahl gezeichneter Geschäftsanteile": "number_of_purchased_shares",
            "Wert eines Geschäftsanteils": "price_of_a_share",
            "Gesamtwert der gezeichneten geschäftsanteile": "price_of_the_purchased_shares",
            "Wirksamkeitsdatum der neuen Anteile": "new_shares_valid_at",
            "Gesamtanzahl der Geno-Anteile": "total_number_of_shares",
            "Gesamtwert der insgesamt dann gehaltenen geschäftsanteile": "total_price_of_shares",
        },
        required=lambda cache: legal_status_is_cooperative(cache=cache),
    )

    bid_tokens = {
        "Rundenname": "round_name",
        "Gebotsliste": "bid_items_html",
        "Gesamtbetrag pro Jahr": "bid_total_per_year",
        "Abholort": "pickup_location",
        "Link zur Beitragsrunde": "bid_link",
        "Enddatum der Beitragsrunde": "bid_end_date",
    }
    register_transactional_trigger(
        name="Beitragsrunde: Gebot erhalten",
        key=Events.BIDDING_ROUND_BID_RECEIVED,
        tokens=bid_tokens,
        required=True,
    )
    register_transactional_trigger(
        name="Beitragsrunde: Gebot geändert",
        key=Events.BIDDING_ROUND_BID_UPDATED,
        tokens=bid_tokens,
        required=True,
    )
    register_transactional_trigger(
        name="Rechnung",
        key=Events.INVOICE_CREATED,
        tokens={
            "Rechnungsnummer": "invoice_number",
            "Rechnungsdatum": "invoice_date",
            "Leistungszeitraum": "period",
            "Betrag": "amount",
            "Fällig am": "due_date",
            "Download-Link": "download_link",
        },
        required=lambda cache: settings.INVOICE_MODULE_ENABLED
        and get_parameter_value(key=ParameterKeys.INVOICE_ENABLED, cache=cache),
    )


def register_transactional_trigger(
    name: str, key: str, tokens: dict = None, required: bool | Callable = False
):
    TransactionalTrigger.register_action(
        name=name,
        key=key,
        required=required,
        tokens=tokens,
        default_content=get_default_mail_content(key=key) if required else None,
    )


def get_default_mail_content(key: str) -> str:
    file_path = f"tapir/wirgarten/email_drafts/{key}.mjml"
    try:
        with open(file_path, "r") as file:
            return file.read()
    except FileNotFoundError:
        raise TapirImproperlyConfigured(
            f"Mail with key {key} is required, there should be a draft file at {file_path}"
        )


def synchronize_waitlist_segment_for_entry(entry):
    static_segment, _ = StaticSegment.objects.get_or_create(name="Warteliste")

    recipient, created = StaticSegmentRecipient.objects.get_or_create(
        segment=static_segment,
        email=entry.email,
        defaults={"first_name": entry.first_name, "last_name": entry.last_name},
    )

    if not created:
        recipient.first_name = entry.first_name
        recipient.last_name = entry.last_name
        recipient.save()


@receiver(post_save, sender=WaitingListEntry)
def create_or_update_recipient(sender, instance, created, **kwargs):
    synchronize_waitlist_segment_for_entry(instance)


@receiver(post_delete, sender=WaitingListEntry)
def delete_recipient(sender, instance, **kwargs):
    try:
        static_segment = StaticSegment.objects.get(name="Warteliste")
        StaticSegmentRecipient.objects.filter(
            segment=static_segment, email=instance.email
        ).delete()
    except (StaticSegment.DoesNotExist, StaticSegmentRecipient.DoesNotExist):
        pass
