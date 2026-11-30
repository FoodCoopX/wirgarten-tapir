import typing

from django.conf import settings
from django.utils.translation import gettext_noop

from tapir.configuration.models import TapirParameterDatatype
from tapir.configuration.parameter import ParameterMeta, get_parameter_value
from tapir.wirgarten.constants import ParameterCategory
from tapir.wirgarten.parameter_keys import ParameterKeys

BIDDING_ROUND_NO_CAPACITY_CHECK_WARNING = gettext_noop(
    "Achtung: In der Beitragsrunde findet keine Kapazitätsprüfung statt. "
    "Aktivierte Optionen können zu Geboten führen, die die verfügbare Kapazität übersteigen."
)

if typing.TYPE_CHECKING:
    from tapir.wirgarten.parameters import ParameterDefinitions


class ParameterDefinitionsBiddingRound:
    @staticmethod
    def _show_only_when_feature_enabled(cache: dict) -> bool:
        return settings.BIDDING_ROUND_FEATURE_ENABLED

    @staticmethod
    def _show_only_when_enabled(cache: dict) -> bool:
        return settings.BIDDING_ROUND_FEATURE_ENABLED and get_parameter_value(
            ParameterKeys.BIDDING_ROUND_ENABLED, cache=cache
        )

    @classmethod
    def define_all_parameters_bidding_round(
        cls, importer: ParameterDefinitions
    ) -> None:
        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_ENABLED,
            label=gettext_noop("Beitragsrunde aktivieren"),
            description=gettext_noop(
                "Hauptschalter für die Beitragsrunde. Wenn deaktiviert, sind alle Beitragsrunden-Seiten nicht erreichbar."
            ),
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=100,
            meta=ParameterMeta(show_only_when=cls._show_only_when_feature_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_URL_ENABLED,
            label=gettext_noop("Öffentliche Beitragsrunden-Seite aktivieren"),
            description=gettext_noop(
                "Wenn deaktiviert, werden nicht angemeldete Besucher zum Login umgeleitet. Angemeldete Mitglieder erreichen die Seite weiterhin; die Admin-Seiten bleiben erreichbar."
            ),
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=99,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_STATUS_ENABLED,
            label=gettext_noop("Status anzeigen"),
            description=gettext_noop(
                "Zeigt den Zwischenstand der Beitragsrunde an. Wenn deaktiviert, ist der Status auch über die öffentliche API nicht abrufbar."
            ),
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=98,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_STATUS_PUBLIC_ENABLED,
            label=gettext_noop("Status öffentlich anzeigen"),
            description=gettext_noop(
                "Erlaubt auch nicht angemeldeten Besuchern den Zwischenstand. Wenn deaktiviert, ist der Status nur für angemeldete Mitglieder abrufbar."
            ),
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=97,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_SEPA_ENABLED,
            label=gettext_noop("SEPA-Lastschrift in der Beitragsrunde anbieten"),
            description=gettext_noop(
                "Wenn aktiviert, können Mitglieder ihre Bankdaten direkt in der Beitragsrunde hinterlegen. Das SEPA-Mandat muss dabei immer neu bestätigt werden."
            ),
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=96,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_FEEDBACK_ENABLED,
            label=gettext_noop("Feedback-Seite bei reiner Gebotsabgabe anzeigen"),
            description=gettext_noop(
                "Wenn aktiviert, wird nach dem Datenschutz-Schritt eine Feedback-Seite angezeigt, auch wenn nur ein Gebot abgegeben wird. Wenn deaktiviert, geht es direkt zur Zusammenfassung."
            ),
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=95,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_PRODUCT_INTRO_ENABLED,
            label=gettext_noop("Produktintro-Seite anzeigen"),
            description=gettext_noop(
                "Wenn aktiviert, wird vor dem Gebot die Produktintro-Seite angezeigt, sofern für den Produktanteil ein Intro-Text oder Accordions gepflegt sind. Wenn deaktiviert, geht es direkt zum Gebot."
            ),
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=94,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_INTRO_TITLE,
            label=gettext_noop("Beitragsrunden-Seite: Titel"),
            description=gettext_noop("Titel der Beitragsrunden-Seite."),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Beitragsrunde",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=90,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_INTRO_TEXT,
            label=gettext_noop("Beitragsrunden-Seite: Einführungstext"),
            description=gettext_noop("Einführungstext auf der Beitragsrunden-Seite."),
            datatype=TapirParameterDatatype.STRING,
            initial_value="In der Beitragsrunde bestimmst du selbst, wie viel dein Ernteanteil kostet. Mit deinem Beitrag finanzierst du die Saison und sorgst dafür, dass die Solidarität in unserer Gemeinschaft wächst.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=89,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_ENDED_TEXT,
            label=gettext_noop(
                "Beitragsrunden-Seite: Text, wenn keine Beitragsrunde aktiv ist"
            ),
            description=gettext_noop(
                "Wird angezeigt, wenn keine Beitragsrunde aktiv ist oder bereits beendet wurde."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value='Die aktuelle Beitragsrunde ist beendet. Du kannst jederzeit Mitglied werden – über unseren <a href="/bestell_wizard/bestell_wizard_mobile">Bestell-Wizard</a> gelangst du direkt zur Anmeldung. Wir freuen uns auf dich!',
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=88,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_LOGIN_TITLE,
            label=gettext_noop("Beitragsrunden-Seite: Titel Anmeldung"),
            description=gettext_noop(
                "Titel des Anmeldeblocks für bestehende Mitglieder."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Du bist bereits Mitglied?",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=87,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_LOGIN_TEXT,
            label=gettext_noop("Beitragsrunden-Seite: Text Anmeldung"),
            description=gettext_noop(
                "Text des Anmeldeblocks für bestehende Mitglieder."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Melde dich an, um dein Gebot abzugeben oder zu ändern.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=86,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_STATUS_TITLE,
            label=gettext_noop("Beitragsrunden-Seite: Titel Zwischenstand"),
            description=gettext_noop(
                "Titel der Karte, die den aktuellen Stand der Beitragsrunde zeigt."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Zwischenstand",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=85,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_STATUS_EXPLANATION,
            label=gettext_noop("Beitragsrunden-Seite: Erklärung Zwischenstand"),
            description=gettext_noop(
                "Erklärung der Kennzahlen Jahresbudget, Ernteanteile und Durchschnittsgebot. HTML erlaubt."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="<strong>Jahresbudget gedeckt</strong>: Wie viel des zu deckenden Jahresbudgets die bisherigen Gebote bereits erreichen. <strong>Ernteanteile vergeben</strong>: Wie viele der verfügbaren Ernteanteile schon geboten wurden. <strong>Durchschnittsgebot</strong>: Der durchschnittliche Beitrag je Anteil und Monat über alle bisherigen Gebote. Der Richtwert deines Anteils steht im nächsten Schritt unter dem Betragsfeld.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=84,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_CHANGE_BEFORE_BID_HINT,
            label=gettext_noop("Beitragsrunde: Hinweis Abholort und Anteilsgröße"),
            description=gettext_noop(
                "Hinweis im Gebotsformular, dass Abholort und Anteilsgröße vor der Gebotsabgabe geändert werden müssen. HTML erlaubt."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Wenn du deinen Abholort oder deine Anteilsgröße zur neuen Saison ändern möchtest, mach das bitte <strong>vor</strong> der Gebotsabgabe. Den Abholort kannst du im Mitgliederbereich ändern; eine andere Anteilsgröße muss je nach Situation über die Organisation angepasst werden. In der Beitragsrunde selbst sind beide nicht einstellbar.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=83,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_SUMMARY_TITLE,
            label=gettext_noop("Beitragsrunden-Seite: Titel Gebotsübersicht"),
            description=gettext_noop(
                "Titel des Schritts, in dem das Gebot zusammengefasst und abgeschickt wird."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="{vorname}, hier nochmal dein Gebot auf einen Blick",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=82,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_PICKUP_LOCATION_TITLE,
            label=gettext_noop("Beitragsrunden-Seite: Titel Abholort"),
            description=gettext_noop("Beschriftung des Abholorts im Gebotsablauf."),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Abholort",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=80,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_DELIVERY_CHARGE_LABEL,
            label=gettext_noop("Beitragsrunden-Seite: Beschriftung Lieferzuschlag"),
            description=gettext_noop(
                "Beschriftung des Lieferzuschlags im Gebotsablauf und in der Zusammenfassung."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Lieferzuschlag",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=79,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_MEMBERSHIP_LABEL,
            label=gettext_noop("Beitragsrunden-Seite: Beschriftung Mitgliedschaft"),
            description=gettext_noop(
                "Beschriftung der Vereins- bzw. Organisationsmitgliedschaft in der Zusammenfassung."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Vereinsmitgliedschaft",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=78,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_PICKUP_LOCATION_HINT,
            label=gettext_noop("Beitragsrunden-Seite: Hinweis Abholort"),
            description=gettext_noop(
                "Tooltip am Abholort im Gebotsablauf. Erklärt, wo der Abholort geändert werden kann."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Du kannst deinen Abholort im Mitgliederbereich ändern.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=77,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_SUBMIT_LABEL,
            label=gettext_noop("Beitragsrunden-Seite: Beschriftung Gebot abgeben"),
            description=gettext_noop(
                "Beschriftung der Schaltfläche zum Absenden des Gebots."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Gebot abgeben",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=75,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_FINAL_SUBMIT_LABEL,
            label=gettext_noop(
                "Beitragsrunden-Seite: Beschriftung Gebot kostenpflichtig abgeben"
            ),
            description=gettext_noop(
                "Beschriftung der Schaltfläche auf der letzten Übersicht, die das Gebot verbindlich abschickt."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Gebot kostenpflichtig abgeben",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=74,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_PRICE_NOTE,
            label=gettext_noop("Beitragsrunden-Seite: Hinweis Brutto/Netto"),
            description=gettext_noop(
                "Hinweis, ob die angezeigten Beträge brutto oder netto sind. Wird im Gebotsformular und in der Zusammenfassung angezeigt."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Alle Beträge sind Endbeträge; eine anfallende Umsatzsteuer ist enthalten.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=76,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_EDIT_BID_LABEL,
            label=gettext_noop("Beitragsrunden-Seite: Beschriftung Gebot ändern"),
            description=gettext_noop(
                "Beschriftung der Schaltfläche, die zurück zum Gebot führt."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Gebot anpassen",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=73,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_PUBLIC_PRIVACY_TITLE,
            label=gettext_noop("Beitragsrunden-Seite: Titel Datenschutz"),
            description=gettext_noop(
                "Titel des Datenschutz-Schritts in der Beitragsrunde."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Du musst uns noch deine Zustimmung geben, damit wir dein Gebot annehmen können.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=81,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_AMOUNT_LABEL,
            label=gettext_noop("Beitragsrunde: Beschriftung Betrag"),
            description=gettext_noop(
                "Beschriftung des Betragsfelds im Gebotsformular."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Dein Gebot (€/Monat)",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=72,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_MIN_AMOUNT_HINT,
            label=gettext_noop("Beitragsrunde: Hinweis Mindestbeitrag"),
            description=gettext_noop(
                "Hinweis auf den Mindestbeitrag im Gebotsformular. Die Variablen {min_amount} und {min_total} werden beim Rendern ersetzt."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Der Mindestbeitrag liegt bei {min_amount} pro Anteil und Monat. Bei deiner Anteilszahl sind das mindestens {min_total} pro Monat. Darunter kann kein Gebot abgegeben werden; beim Gebot mit Gebotsspanne gilt er für Wunsch und Schmerzgrenze.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=71,
            meta=ParameterMeta(
                vars_hint=["min_amount", "min_total"],
                textarea=True,
                show_only_when=cls._show_only_when_enabled,
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_MIN_AMOUNT_ERROR,
            label=gettext_noop("Beitragsrunde: Fehlertext Mindestbeitrag"),
            description=gettext_noop(
                "Fehlermeldung, wenn ein Gebot unter dem Mindestbeitrag liegt. Die Variable {min_amount} wird beim Rendern ersetzt."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Der Mindestbeitrag liegt bei {min_amount} pro Anteil und Monat. Bitte erhöhe dein Gebot.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=70,
            meta=ParameterMeta(
                vars_hint=["min_amount"],
                textarea=True,
                show_only_when=cls._show_only_when_enabled,
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_REFERENCE_VALUE_LABEL,
            label=gettext_noop("Beitragsrunde: Beschriftung Richtwert"),
            description=gettext_noop(
                "Beschriftung des Richtwerts im Produkt-Karussell und in der Zusammenfassung."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Richtwert",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=69,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_REFERENCE_VALUE_HINT,
            label=gettext_noop("Beitragsrunde: Hinweis Richtwert"),
            description=gettext_noop(
                "Hinweis auf den Richtwert im Gebotsformular. Die Variable {reference_value} wird beim Rendern ersetzt."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Der Richtwert liegt bei {reference_value} pro Anteil und Monat. Er ist eine Orientierung aus dem Jahresbudget, kein Festpreis.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=68,
            meta=ParameterMeta(
                vars_hint=["reference_value"],
                show_only_when=cls._show_only_when_enabled,
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_SIMPLE_EXPLANATION,
            label=gettext_noop("Beitragsrunde: Erklärung einfaches Gebot"),
            description=gettext_noop(
                "Erklärungstext für das einfache Gebot (ein Betrag)."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Du gibst einen Betrag an: So viel möchtest du pro Monat für deinen Ernteanteil zahlen. Der Betrag gilt für die ganze Saison.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=67,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_RANGE_EXPLANATION,
            label=gettext_noop("Beitragsrunde: Erklärung Gebotsspanne"),
            description=gettext_noop(
                "Erklärungstext für das Gebot mit Gebotsspanne (zwei Beträge)."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Du gibst zwei Beträge an: Grün ist dein Wunsch, Rot ist deine Schmerzgrenze. Der tatsächliche Betrag wird gleichmäßig zwischen beiden ermittelt. Je höher die Deckung, desto näher liegt er an Rot.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=66,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_GREEN_LABEL,
            label=gettext_noop("Beitragsrunde: Beschriftung Grün"),
            description=gettext_noop(
                "Beschriftung des grünen Betrags (Wunsch) im Gebot mit Gebotsspanne."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Gebot Grün (Wunsch)",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=65,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_YELLOW_LABEL,
            label=gettext_noop("Beitragsrunde: Beschriftung Gelb"),
            description=gettext_noop(
                "Beschriftung des gelben Betrags (Zufrieden); nur für einfache Runden mit drei Stufen."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Gelb (Zufrieden)",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=64,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_RED_LABEL,
            label=gettext_noop("Beitragsrunde: Beschriftung Rot"),
            description=gettext_noop(
                "Beschriftung des roten Betrags (Schmerzgrenze) im Gebot mit Gebotsspanne."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Rot (Schmerzgrenze)",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=63,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_LEVEL_1_LABEL,
            label=gettext_noop("Beitragsrunde: Beschriftung Gebotsstufe 1"),
            description=gettext_noop(
                "Beschriftung der ersten Gebotsstufe im einfachen Gebot."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Gebot 1",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=62,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_LEVEL_2_LABEL,
            label=gettext_noop("Beitragsrunde: Beschriftung Gebotsstufe 2"),
            description=gettext_noop(
                "Beschriftung der zweiten Gebotsstufe im einfachen Gebot."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Gebot 2",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=61,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_LEVEL_3_LABEL,
            label=gettext_noop("Beitragsrunde: Beschriftung Gebotsstufe 3"),
            description=gettext_noop(
                "Beschriftung der dritten Gebotsstufe im einfachen Gebot."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Gebot 3",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=60,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_LIVE_YEARLY_LABEL,
            label=gettext_noop("Beitragsrunde: Beschriftung Jahresbeitrag"),
            description=gettext_noop(
                "Beschriftung der laufenden Jahresbeitrags-Berechnung im Gebotsformular."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Das ergibt pro Jahr:",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=59,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_MONTHLY_HINT,
            label=gettext_noop("Beitragsrunde: Hinweis Monatsbeträge"),
            description=gettext_noop(
                "Hinweis, dass alle eingegebenen Beträge Monatsbeträge sind."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Alle Beträge sind Monatsbeträge (€/Monat).",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=58,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_MONTHLY_UNIT,
            label=gettext_noop("Beitragsrunde: Einheit Monatsbetrag"),
            description=gettext_noop(
                "Einheit neben den Betragsfeldern, z. B. €/Monat."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="€/Monat",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=57,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_YEARLY_UNIT,
            label=gettext_noop("Beitragsrunde: Einheit Jahresbetrag"),
            description=gettext_noop("Einheit neben dem Jahresbetrag, z. B. €/Jahr."),
            datatype=TapirParameterDatatype.STRING,
            initial_value="€/Jahr",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=56,
            meta=ParameterMeta(show_only_when=cls._show_only_when_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_CONFIRM_TEXT,
            label=gettext_noop("Beitragsrunde: Bestätigungstext"),
            description=gettext_noop(
                "Text auf dem Bestätigungsschritt vor dem Absenden des Gebots."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Bitte prüfe deine Angaben und bestätige dein Gebot.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=55,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_SUCCESS_TEXT,
            label=gettext_noop("Beitragsrunde: Erfolgstext"),
            description=gettext_noop(
                "Text nach dem erfolgreichen Absenden des Gebots."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Danke! Dein Gebot ist bei uns angekommen. Du kannst es bis zum Ende der Beitragsrunde jederzeit ändern.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=54,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_ERROR_TEXT,
            label=gettext_noop("Beitragsrunde: Fehlertext"),
            description=gettext_noop(
                "Allgemeiner Fehlertext, wenn das Gebot nicht gespeichert werden konnte."
            ),
            datatype=TapirParameterDatatype.STRING,
            initial_value="Das Gebot konnte nicht gespeichert werden. Bitte prüfe deine Angaben.",
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=53,
            meta=ParameterMeta(
                textarea=True, show_only_when=cls._show_only_when_enabled
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_SHARES_ENABLED,
            label=gettext_noop("Anzahl der Anteile änderbar"),
            description=gettext_noop(
                "Wenn aktiviert, können Mitglieder im Schritt „Ernteanteile & Gebot“ die Anzahl der Anteile mit Plus- und Minus-Schaltflächen ändern. Wenn deaktiviert, wird die Mengenwahl ausgeblendet. Nur Darstellung: serverseitig wird die Eingabe nicht eingeschränkt, ein Umschalten macht bestehende Gebote nicht ungültig."
            ),
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=93,
            meta=ParameterMeta(
                warning=BIDDING_ROUND_NO_CAPACITY_CHECK_WARNING,
                show_only_when=cls._show_only_when_enabled,
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.BIDDING_ROUND_BID_CAROUSEL_ENABLED,
            label=gettext_noop("Produkt-Karussell anzeigen"),
            description=gettext_noop(
                "Wenn aktiviert, können Mitglieder im Schritt „Ernteanteile & Gebot“ die Produktvariante über das Karussell wechseln. Wenn deaktiviert, wird das Karussell ausgeblendet. Nur Darstellung: serverseitig wird die Eingabe nicht eingeschränkt, ein Umschalten macht bestehende Gebote nicht ungültig."
            ),
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            category=ParameterCategory.BIDDING_ROUND,
            order_priority=92,
            meta=ParameterMeta(
                warning=BIDDING_ROUND_NO_CAPACITY_CHECK_WARNING,
                show_only_when=cls._show_only_when_enabled,
            ),
        )
