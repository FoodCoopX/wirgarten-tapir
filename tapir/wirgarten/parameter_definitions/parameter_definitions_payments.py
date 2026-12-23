import datetime
import typing

from django.core.validators import MinValueValidator, MaxValueValidator

from tapir.configuration.models import TapirParameterDatatype
from tapir.configuration.parameter import ParameterMeta, get_parameter_value
from tapir.payments.config import IntendedUseTokens
from tapir.payments.services.mandate_reference_pattern_validator import (
    MandateReferencePatternValidator,
)
from tapir.payments.services.payment_parameter_validator import (
    PaymentParameterValidator,
)
from tapir.wirgarten.constants import ParameterCategory
from tapir.wirgarten.parameter_definitions.parameter_definitions_invoice import (
    ParameterDefinitionsInvoice,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import legal_status_is_cooperative

if typing.TYPE_CHECKING:
    from tapir.wirgarten.parameters import (
        ParameterDefinitions,
    )

WARNING_USE_EDITOR = "Es ist empfohlen dieses Parameter nicht direkt zu ändern sondern den Editor zu nutzen, nutz dafür den Knopf am Textfeld Rechts"
DESCRIPTION_REQUIRED_FOR_PAYMENT_XML = "Wird im Export der Lastschriften oben eingefügt, da für Umwandlung in XML-Datei notwendig."


class ParameterDefinitionsPayments:
    @classmethod
    def define_all_parameters_payments(cls, importer: ParameterDefinitions):
        from tapir.wirgarten.validators import validate_date_is_first_of_month
        from tapir.payments.models import MemberPaymentRhythm
        from tapir.payments.services.member_payment_rhythm_service import (
            MemberPaymentRhythmService,
        )

        order_priority = 100

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_DUE_DAY,
            label="Fälligkeitsdatum der Beitragszahlungen (Tag des Monats)",
            datatype=TapirParameterDatatype.INTEGER,
            initial_value=15,
            description="Der Tag im Monat an dem Beitragszahlungen für Abonnements fällig sind.",
            category=ParameterCategory.PAYMENT,
            meta=ParameterMeta(
                validators=[
                    MinValueValidator(limit_value=1),
                    MaxValueValidator(limit_value=31),
                ]
            ),
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_DEFAULT_RHYTHM,
            label="Standard Zahlungsintervall.",
            datatype=TapirParameterDatatype.STRING,
            initial_value=MemberPaymentRhythm.Rhythm.MONTHLY,
            description="Zahlungsintervall das vorausgewählt ist im BestellWizard.",
            category=ParameterCategory.PAYMENT,
            meta=ParameterMeta(
                options_callable=lambda cache: [
                    (rhythm, MemberPaymentRhythmService.get_rhythm_display_name(rhythm))
                    for rhythm in MemberPaymentRhythmService.get_allowed_rhythms(
                        cache=cache
                    )
                ]
            ),
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_ALLOWED_RHYTHMS,
            label="Erlaubte Zahlungsintervalle.",
            datatype=TapirParameterDatatype.STRING,
            initial_value=", ".join(
                [str(choice[1]) for choice in MemberPaymentRhythm.Rhythm.choices]
            ),
            description="Zahlungsintervalle die ausgewählt werden können, als Komma-getrennte liste. Beispiel: 'Monatlich, Vierteljährlich, Halbjährlich, Jährlich'.",
            category=ParameterCategory.PAYMENT,
            meta=ParameterMeta(
                validators=[MemberPaymentRhythmService.validate_rhythms]
            ),
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_START_DATE,
            label="Start-Datum für die Zahlungen",
            datatype=TapirParameterDatatype.DATE,
            initial_value=datetime.date.today().replace(day=1),
            description="Ab welche Datum sollen Zahlungen eingezogen werden. Es ist relevant wenn Verträge in Tapir importiert werden wo außerhalb von Tapir Zahlungen schon eingezogen sind.",
            category=ParameterCategory.PAYMENT,
            meta=ParameterMeta(validators=[validate_date_is_first_of_month]),
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_PARTIAL_MONTH_PROPORTIONAL_START_DATE,
            label="Start-Datum für anteilige Abrechnung von Teilmonaten",
            datatype=TapirParameterDatatype.DATE,
            initial_value=datetime.date(year=2028, month=1, day=1),
            description="Ab diesem Monat kosten Teilmonate den Monatspreis × eigene Liefertermine ÷ alle Liefertermine des Monats, und ein Joker wird mit Monatspreis ÷ Liefertermine des Monats gutgeschrieben. Monate davor werden nach der alten Formel abgerechnet: voller Monatspreis ab einer Mindestanzahl Lieferungen im Monat (wöchentlich 4, 14-täglich 2, 4-wöchentlich 1), sonst pro Lieferung bzw. Joker Monatspreis × 12 ÷ Wochen im Jahr (× 2 bei 14-täglich, × 4 bei 4-wöchentlich).",
            category=ParameterCategory.PAYMENT,
            meta=ParameterMeta(validators=[validate_date_is_first_of_month]),
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_ORGANISATION_IBAN,
            label="IBAN der Organisation",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description=DESCRIPTION_REQUIRED_FOR_PAYMENT_XML,
            category=ParameterCategory.PAYMENT,
            meta=ParameterMeta(validators=[PaymentParameterValidator.validate_iban]),
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_ORGANISATION_BIC,
            label="BIC der Organisation",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description=DESCRIPTION_REQUIRED_FOR_PAYMENT_XML,
            category=ParameterCategory.PAYMENT,
            meta=ParameterMeta(validators=[PaymentParameterValidator.validate_bic]),
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_ORGANISATION_BANK_NAME,
            label="Name der Bank der Organisation",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Erscheint auf der Rechnung in der Fußzeile über IBAN und BIC; darf leer bleiben.",
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=ParameterDefinitionsInvoice.show_only_when_invoices_enabled
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER,
            label="Gläubiger-Identifikationsnummer",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description=DESCRIPTION_REQUIRED_FOR_PAYMENT_XML,
            category=ParameterCategory.PAYMENT,
            meta=ParameterMeta(
                validators=[PaymentParameterValidator.validate_creditor_identifier]
            ),
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_MANDATE_REFERENCE_PATTERN,
            label="Mandatsreferenz-Muster",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{nachname}{vorname}/{zufall}",
            description="Nach welchem Muster die Mandatsreferenz generiert werden soll. <br /> "
            "Damit es immer einzigartig ist müssen mindestens einer dieser Token verwendet werden: {mitgliedsnummer_kurz}, {mitgliedsnummer_lang}, {mitgliedsnummer_ohne_prefix}, {zufall}. <br />"
            "Die Tokens {vorname} und {nachname} nehmen jeweils nur die erste 5 Buchstaben. <br />"
            "Soll dieses Parameter geändert werden, bleiben bestehende Mandatsreferenzen unverändert.",
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                vars_hint=[
                    MandateReferencePatternValidator.TOKEN_FIRST_NAME,
                    MandateReferencePatternValidator.TOKEN_LAST_NAME,
                    MandateReferencePatternValidator.TOKEN_MEMBER_NUMBER_SHORT,
                    MandateReferencePatternValidator.TOKEN_MEMBER_NUMBER_LONG,
                    MandateReferencePatternValidator.TOKEN_MEMBER_NUMBER_WITHOUT_PREFIX,
                    MandateReferencePatternValidator.TOKEN_RANDOM,
                ],
                validators=[MandateReferencePatternValidator.validate_pattern],
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM,
            label="Personalisierte Verwendungszwecke aktivieren",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description="",
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_INTENDED_USE_COOP_SHARES,
            label="Verwendungszweck für Genoanteilsbuchungen",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{betriebsname}, {anzahl_geno_anteile} GenoAnteile\n{nachname} {mitgliedsnummer_lang}\nBeitritt: {beitrittsdatum}",
            description=WARNING_USE_EDITOR,
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, cache=cache
                )
                and legal_status_is_cooperative(cache=cache),
                textarea=True,
                vars_hint=IntendedUseTokens.COMMON_TOKENS
                + IntendedUseTokens.COOP_SHARE_TOKENS,
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_INTENDED_USE_COOP_SHARES_INSTALMENT,
            label="Verwendungszweck für Genoanteilsbuchungen in Raten",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{anzahl_geno_anteile} {betriebsname} GenoAnteil Rate {ratennummer}/{anzahl_raten}\nBeitritt {beitrittsdatum}\n9{mitgliedsnummer_ohne_prefix}\n{mitgliedsnummer_lang}",
            description=WARNING_USE_EDITOR,
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, cache=cache
                )
                and get_parameter_value(
                    ParameterKeys.COOP_SHARES_INSTALMENTS_ENABLED, cache=cache
                ),
                textarea=True,
                vars_hint=IntendedUseTokens.COMMON_TOKENS
                + IntendedUseTokens.COOP_SHARE_TOKENS
                + IntendedUseTokens.COOP_SHARE_INSTALMENT_TOKENS,
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_INTENDED_USE_MONTHLY_INVOICE,
            label="Verwendungszweck für Beitragsabbuchungen regulär",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{betriebsname}\n{nachname} {mitgliedsnummer_lang}\n{vertragsliste}",
            description=WARNING_USE_EDITOR,
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, cache=cache
                ),
                textarea=True,
                vars_hint=IntendedUseTokens.COMMON_TOKENS
                + IntendedUseTokens.CONTRACT_TOKENS,
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_INTENDED_USE_MONTHLY_INVOICE_SOLIDARITY_SUPPORTED,
            label="Verwendungszweck für Beitragsabbuchungen solidarisch finanziert",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{betriebsname}\n{nachname} {mitgliedsnummer_lang}\n{vertragsliste}\nBeitrag solid.finanziert",
            description=WARNING_USE_EDITOR,
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, cache=cache
                ),
                textarea=True,
                vars_hint=IntendedUseTokens.COMMON_TOKENS
                + IntendedUseTokens.CONTRACT_TOKENS,
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_INTENDED_USE_SOLI_CONTRIBUTION_ONLY,
            label="Verwendungszweck für Beitragsabbuchungen wenn Fördermitglied",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{betriebsname}\n{nachname} {mitgliedsnummer_lang}\nSolidarbeitrag",
            description=WARNING_USE_EDITOR,
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, cache=cache
                ),
                textarea=True,
                vars_hint=IntendedUseTokens.COMMON_TOKENS
                + IntendedUseTokens.CONTRACT_TOKENS,
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_INTENDED_USE_MULTIPLE_MONTH_INVOICE,
            label="Verwendungszweck für Beitragsabbuchungen erstmalig",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{betriebsname}\n{nachname} {mitgliedsnummer_lang}\n{vertragsliste}\nSonderbeitrag",
            description="Wird verwendet typischerweise in der Probezeit, wenn eine Buchung mehr Monate abdeckt als normal. "
            + WARNING_USE_EDITOR,
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, cache=cache
                ),
                textarea=True,
                vars_hint=IntendedUseTokens.COMMON_TOKENS
                + IntendedUseTokens.CONTRACT_TOKENS,
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_INTENDED_USE_LAST_INVOICE,
            label="Verwendungszweck für Beitragsabbuchungen letztmalig",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{betriebsname}\n{nachname} {mitgliedsnummer_lang}\n{vertragsliste}\nLetzte Abbuchung",
            description="Wird verwendet für die letzte Buchung, wenn alle Verträge, positiven Solidarbeiträge und kostenpflichtigen Vereinsmitgliedschaften des Mitglieds gekündigt sind und spätestens am Ende des abgebuchten Zeitraums enden. "
            + "Nicht gekündigte Verträge gelten als verlängert, da sie automatisch oder vom Mitglied noch im letzten Monat der Anbauperiode verlängert werden können. "
            + WARNING_USE_EDITOR,
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, cache=cache
                ),
                textarea=True,
                vars_hint=IntendedUseTokens.COMMON_TOKENS
                + IntendedUseTokens.CONTRACT_TOKENS,
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_INTENDED_USE_JOKER_CREDIT,
            label="Verwendungszweck für Joker-Gutschriften",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{betriebsname}\n{nachname} {mitgliedsnummer_lang}\n{anzahl_an_joker}",
            description="Wird verwendet in der Export zu Mitglieder, als Spalte neben der Gutschristwert. "
            + WARNING_USE_EDITOR,
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, cache=cache
                ),
                textarea=True,
                vars_hint=IntendedUseTokens.COMMON_TOKENS
                + IntendedUseTokens.JOKER_TOKENS,
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_INTENDED_USE_CREDIT_PAYOUT,
            label="Verwendungszweck für Gutschrifts-Auszahlungen",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{betriebsname}\n{nachname} {mitgliedsnummer_lang}\nGutschrift {monat}",
            description="Wird im Verwendungszweck der Auszahlungsdatei verwendet. "
            "Das Muster wird direkt bearbeitet; die verfügbaren Variablen stehen über dem Textfeld.",
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM, cache=cache
                ),
                textarea=True,
                vars_hint=IntendedUseTokens.COMMON_TOKENS
                + IntendedUseTokens.CREDIT_PAYOUT_TOKENS,
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_SEND_CSV_FILE_PER_MAIL,
            label="CSV-Datei zu Lastschriften automatisch beim Export per Mail an dem Admin versenden",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description="",
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_SEND_XML_FILE_PER_MAIL,
            label="XML-Datei zu Lastschriften automatisch beim Export per Mail an dem Admin versenden",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            description="",
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.PAYMENT_EXPORT_EXCLUSION_ENABLED,
            label="Mitglieder zeitweise vom Zahlungsexport ausschließen",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description="Wenn aktiviert, können Admins auf der Mitgliedsseite Zeiträume eintragen, in denen die regelmäßigen Zahlungen "
            "des Mitglieds (Verträge, Solidarbeitrag, Vereinsbeitrag, Liefergebühren) nicht in die Lastschrift-Exporte übernommen werden, "
            "z. B. weil die Organisation dem Mitglied ein Darlehen über seinen Anteil zurückzahlt. Genossenschaftsanteile werden weiterhin eingezogen. "
            "Wenn deaktiviert, werden eingetragene Zeiträume ignoriert, bleiben aber gespeichert.",
            category=ParameterCategory.PAYMENT,
            order_priority=order_priority,
        )
        order_priority -= 1
