import typing

from django.conf import settings
from django.core.validators import (
    MaxLengthValidator,
    MaxValueValidator,
    MinValueValidator,
)

from tapir.configuration.models import TapirParameterDatatype
from tapir.configuration.parameter import ParameterMeta, get_parameter_value
from tapir.invoice.config import (
    INVOICE_PDF_KIND_MINIMAL,
    INVOICE_PDF_KIND_ZUGFERD,
    OPTIONS_DELIVERY_CHARGE_TAX_CATEGORY,
    OPTIONS_INVOICE_TAX_REGIME,
)
from tapir.invoice.services.invoice_mail_schedule import InvoiceMailSchedule
from tapir.invoice.services.invoice_number_pattern_validator import (
    InvoiceNumberPatternValidator,
)
from tapir.wirgarten.constants import ParameterCategory
from tapir.wirgarten.models import ProductType
from tapir.wirgarten.parameter_keys import ParameterKeys

if typing.TYPE_CHECKING:
    from tapir.wirgarten.parameters import (
        ParameterDefinitions,
    )


OPTIONS_INVOICE_PDF_KIND = [
    (INVOICE_PDF_KIND_ZUGFERD, "ZUGFeRD (PDF/A-3b mit E-Rechnungsdaten)"),
    (INVOICE_PDF_KIND_MINIMAL, "Minimal (nur PDF, ohne E-Rechnungsdaten)"),
]


OPTIONS_ZERO_TAX_CATEGORY = [
    ("O", "O – nicht steuerbar"),
    ("E", "E – steuerfrei (§ 4 UStG)"),
    ("S", "S – steuerpflichtig"),
]


def _product_type_options(cache):
    return [("", "Kein fester Produkttyp (höchster Satz der Verträge)")] + [
        (product_type.id, product_type.name)
        for product_type in ProductType.objects.order_by("name")
    ]


class ParameterDefinitionsInvoice:
    @staticmethod
    def show_only_when_module_enabled(cache: dict) -> bool:
        return settings.INVOICE_MODULE_ENABLED

    @staticmethod
    def show_only_when_invoices_enabled(cache: dict) -> bool:
        return settings.INVOICE_MODULE_ENABLED and get_parameter_value(
            key=ParameterKeys.INVOICE_ENABLED, cache=cache
        )

    @classmethod
    def define_all_parameters_invoice(cls, importer: ParameterDefinitions):
        order_priority = 100

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_ENABLED,
            label="Rechnungsstellung aktivieren",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description="Wenn aktiv, werden Rechnungen erzeugt.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1
        importer.parameter_definition(
            key=ParameterKeys.INVOICE_MAIL_SEND_ENABLED,
            label="Rechnungsversand aktivieren",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            description="Wenn aktiv, verschickt Tapir die Rechnungen automatisch per E-Mail. "
            "Ist der Schalter aus, werden Rechnungen weiterhin erzeugt und im "
            "Mitgliederbereich angezeigt, aber nicht automatisch versendet; der Versand "
            "erfolgt dann manuell in der Rechnungsliste.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1
        importer.parameter_definition(
            key=ParameterKeys.INVOICE_MAIL_SEND_DAY,
            label="Rechnungsversand ab Tag des Monats",
            datatype=TapirParameterDatatype.INTEGER,
            initial_value=0,
            description="Ab welchem Tag im Monat der automatische Versand läuft, gezählt ab "
            "dem 1.: 0 = ab dem 1., 1 = ab dem 2., 5 = ab dem 6. Ab diesem Tag verschickt "
            "Tapir bei jedem Prüflauf (alle 15 Minuten) alle noch nicht versendeten "
            "Rechnungen. So werden auch Rechnungen erfasst, die erst später im Monat "
            "entstehen.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(
                validators=[
                    MinValueValidator(limit_value=0),
                    MaxValueValidator(limit_value=27),
                ]
            ),
        )
        order_priority -= 1
        importer.parameter_definition(
            key=ParameterKeys.INVOICE_MAIL_SEND_TIME,
            label="Uhrzeit des Rechnungsversands",
            datatype=TapirParameterDatatype.STRING,
            initial_value="07:00",
            description="Uhrzeit, ab der die Rechnungs-Mails am Versandtag rausgehen "
            "(Serverzeit), Format HH:MM, z. B. 07:00. Tapir prüft alle 15 Minuten und "
            "verschickt spätestens beim nächsten Prüflauf.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(validators=[InvoiceMailSchedule.validate_time]),
        )
        order_priority -= 1
        importer.parameter_definition(
            key=ParameterKeys.INVOICE_RECONCILIATION_ENABLED,
            label="Zahlungskontrolle aktivieren",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description="Wenn aktiv, erscheint die Zahlungskontrolle in der Verwaltung: eine Zeile pro Mitglied mit Rechnungen, Gutschriften, Lastschriften und Auszahlungen.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            label="Steuerkategorie des Solidarbeitrags ohne Produktvertrag",
            datatype=TapirParameterDatatype.STRING,
            initial_value="O",
            description="O = nicht steuerbar (Spende/echter Beitrag, eigene O-Rechnung), "
            "E = steuerfrei nach § 4 UStG, S = steuerpflichtig. Der Prozentsatz steht im "
            "Parameter darunter; O darf nicht mit S/E auf einer Rechnung stehen. Gilt nur für "
            "Zeiträume ohne Produktvertrag; mit Vertrag folgt der Solidarbeitrag den Produkten. "
            "Änderungen wirken nur auf danach erzeugte Rechnungen.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(options=OPTIONS_ZERO_TAX_CATEGORY),
        )
        order_priority -= 1
        importer.parameter_definition(
            key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT,
            label="Steuersatz des Solidarbeitrags ohne Produktvertrag in %",
            datatype=TapirParameterDatatype.DECIMAL,
            initial_value=7.0,
            description="Nur bei Kategorie S. Übliche Sätze: 7 % (Anlage 2), 19 % (Regelsatz), "
            "7,8 %/5,5 % (§ 24). Tapir prüft nur, ob es eine gültige Prozentzahl zwischen 0 und "
            "100 ist.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(
                validators=[
                    MinValueValidator(limit_value=0),
                    MaxValueValidator(limit_value=100),
                ],
                show_only_when=lambda cache: get_parameter_value(
                    key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
                    cache=cache,
                )
                == "S",
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_TAX_PRODUCT_TYPE,
            label="Produkttyp für den Steuersatz des Solidarbeitrags",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Produkttyp, auf den sich der Solidarbeitrag steuerlich bezieht "
            "(in der Regel der Ernteanteil). Ist der Parameter leer oder hat das Mitglied "
            "keinen Vertrag dieses Typs, gilt der höchste Steuersatz unter den "
            "Produktverträgen des Mitglieds. Ohne Produktvertrag gilt die Kategorie "
            "'Solidarbeitrag ohne Produktvertrag'.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(options_callable=_product_type_options),
        )
        order_priority -= 1
        importer.parameter_definition(
            key=ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY,
            label="Steuerkategorie des Lieferzuschlags",
            datatype=TapirParameterDatatype.STRING,
            initial_value="FOLLOW_PRODUCTS",
            description="FOLLOW_PRODUCTS = Standard: folgt den Produkten (höchster Satz der "
            "Produktverträge, O bei reinen O-Verträgen, E im § 19-Regime). TAX_RATE und O "
            "setzen den Lieferzuschlag unabhängig von den Produkten.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(options=OPTIONS_DELIVERY_CHARGE_TAX_CATEGORY),
        )
        order_priority -= 1
        importer.parameter_definition(
            key=ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT,
            label="Steuersatz des Lieferzuschlags in %",
            datatype=TapirParameterDatatype.DECIMAL,
            initial_value=7.0,
            description="Nur bei Kategorie TAX_RATE. Übliche Sätze: 7 %, 19 %, 7,8 %/5,5 %. "
            "Tapir prüft nur, ob es eine gültige Prozentzahl zwischen 0 und 100 ist.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(
                validators=[
                    MinValueValidator(limit_value=0),
                    MaxValueValidator(limit_value=100),
                ],
                show_only_when=lambda cache: get_parameter_value(
                    key=ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY,
                    cache=cache,
                )
                == "TAX_RATE",
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_TAX_EXEMPTION_REASON,
            label="Freistellungsgrund für steuerfreie Positionen (E, § 4 UStG)",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Steuerfrei nach § 4 UStG",
            description="Text (BT-120) für Positionen der Kategorie E nach § 4 UStG. "
            "Für § 19 gilt der eigene Parameter; der konkrete § 4-Tatbestand kann "
            "hier nachgetragen werden.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_TAX_EXEMPTION_REASON_CODE,
            label="VATEX-Code für steuerfreie Positionen (E)",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Optionaler Code (BT-121) aus der CEF-VATEX-Liste, z. B. "
            "VATEX-EU-132-1L. Leer lassen, wenn der Freistellungsgrund als Text genügt.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_TAX_REGIME,
            label="Umsatzsteuer-Regime",
            datatype=TapirParameterDatatype.STRING,
            initial_value="STANDARD",
            description="STANDARD = Regelbesteuerung (§ 12 UStG, 7 %/19 %). "
            "SECTION_24 = Durchschnittssätze für landwirtschaftliche Betriebe "
            "(§ 24 UStG, 7,8 %/5,5 %/19 %, kein Vorsteuerabzug). "
            "SECTION_19 = Kleinunternehmer (§ 19 UStG, E / 0 %, kein Vorsteuerabzug, "
            "keine USt-IdNr. auf der Rechnung). Schwellen und Vorsteuer prüft der "
            "Steuerberater.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(options=OPTIONS_INVOICE_TAX_REGIME),
        )
        order_priority -= 1
        importer.parameter_definition(
            key=ParameterKeys.INVOICE_SECTION_19_EXEMPTION_REASON,
            label="Freistellungsgrund für Kleinunternehmer (§ 19 UStG)",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Steuerbefreiung für Kleinunternehmer nach § 19 UStG",
            description="Text (BT-120) für Positionen der Kategorie E im Regime "
            "SECTION_19. Ein VATEX-Code ist dafür nicht vorgesehen.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1
        importer.parameter_definition(
            key=ParameterKeys.INVOICE_NUMBER_PATTERN,
            label="Rechnungsnummer-Muster",
            datatype=TapirParameterDatatype.STRING,
            initial_value="RE-{YEAR}-{MONTH}-{INVOICE_NUMBER}",
            description="Muster, aus dem die Rechnungsnummer gebaut wird. Tokens: "
            "{YEAR} (vierstellig), {MONTH} (zweistellig), {DAY} (zweistellig), "
            "{INVOICE_NUMBER} (laufende Nummer, aufgefüllt auf die Stellenzahl). "
            "{INVOICE_NUMBER} ist Pflicht. Beispiel: "
            "'RE-{YEAR}-{MONTH}-{INVOICE_NUMBER}' ergibt RE-2026-01-0001.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(
                vars_hint=InvoiceNumberPatternValidator.ALL_TOKENS,
                validators=[
                    InvoiceNumberPatternValidator.validate_pattern,
                    MaxLengthValidator(
                        limit_value=InvoiceNumberPatternValidator.MAX_PATTERN_LENGTH
                    ),
                ],
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_CREDIT_NOTE_NUMBER_PATTERN,
            label="Gutschriftsnummer-Muster",
            datatype=TapirParameterDatatype.STRING,
            initial_value="GU-{YEAR}-{MONTH}-{INVOICE_NUMBER}",
            description="Muster, aus dem die Gutschriftsnummer gebaut wird. Gutschriften haben "
            "einen eigenen Nummernkreis. Tokens: {YEAR} (vierstellig), {MONTH} (zweistellig), "
            "{DAY} (zweistellig), {INVOICE_NUMBER} (laufende Nummer, aufgefüllt auf die "
            "Stellenzahl). {INVOICE_NUMBER} ist Pflicht. Beispiel: "
            "'GU-{YEAR}-{MONTH}-{INVOICE_NUMBER}' ergibt GU-2026-01-0001.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(
                vars_hint=InvoiceNumberPatternValidator.ALL_TOKENS,
                validators=[
                    InvoiceNumberPatternValidator.validate_pattern,
                    MaxLengthValidator(
                        limit_value=InvoiceNumberPatternValidator.MAX_PATTERN_LENGTH
                    ),
                ],
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_NUMBER_ZERO_PAD_LENGTH,
            label="Stellenzahl der laufenden Nummer",
            datatype=TapirParameterDatatype.INTEGER,
            initial_value=4,
            description="Auf wie viele Stellen die laufende Nummer ({INVOICE_NUMBER}) mit führenden Nullen aufgefüllt wird.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(
                validators=[
                    MinValueValidator(limit_value=1),
                    MaxValueValidator(limit_value=10),
                ]
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_NUMBER_START_VALUE,
            label="Startwert der laufenden Rechnungsnummer",
            datatype=TapirParameterDatatype.INTEGER,
            initial_value=1,
            description="Mit welcher laufenden Nummer die Nummerierung beginnt.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(validators=[MinValueValidator(limit_value=1)]),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_NUMBER_RESET_YEARLY,
            label="Rechnungsnummer jährlich zurücksetzen",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            description="Wenn aktiv, beginnt die laufende Nummer jedes Jahr wieder beim Startwert. Die Nummern bleiben über Jahre nur eindeutig, wenn {YEAR} im Muster steht.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_PAYMENT_TERM_DAYS,
            label="Zahlungsziel der Rechnungen (Tage)",
            datatype=TapirParameterDatatype.INTEGER,
            initial_value=14,
            description="Anzahl Tage ab Rechnungsdatum, bis die Rechnung fällig ist.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(validators=[MinValueValidator(limit_value=0)]),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_PDF_TITLE,
            label="Titel auf der Rechnung",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Rechnung",
            description="Überschrift oben auf der Rechnung.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_PDF_INTRO_TEXT,
            label="Einleitungstext auf der Rechnung",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Text oberhalb der Rechnungspositionen, darf leer bleiben.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(textarea=True),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_PDF_FOOTER_TEXT,
            label="Fußtext auf der Rechnung",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Text unterhalb der Rechnungssumme, darf leer bleiben.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(textarea=True),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_PDF_PAYMENT_TERMS_TEXT,
            label="Zahlungssatz auf der Rechnung",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Der Betrag wird zum vereinbarten Zahlungsziel per SEPA-Lastschriftmandat von uns eingezogen.",
            description="Satz unter der Rechnungssumme, der auf das Zahlungsziel hinweist.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(textarea=True),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_PDF_CREDIT_TITLE,
            label="Titel auf der Gutschrift",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Gutschrift",
            description="Überschrift oben auf einer Gutschrift (Rechnungsgutschrift).",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_PDF_CREDIT_INTRO_TEXT,
            label="Einleitungstext auf der Gutschrift",
            datatype=TapirParameterDatatype.STRING,
            initial_value="anbei erhältst du eine Gutschrift zur Rechnung {rechnungsnummer} vom {rechnungsdatum} für die genannten Leistungszeiträume.",
            description="Text oberhalb der Gutschriftspositionen. Verfügbare Token: {vorname}, {rechnungsnummer}, {rechnungsdatum} (der korrigierten Rechnung).",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(textarea=True),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_PDF_CREDIT_PAYMENT_TERMS_TEXT,
            label="Zahlungssatz auf der Gutschrift",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Der Gutschriftsbetrag wird auf das hinterlegte Konto ausgezahlt.",
            description="Satz unter der Gutschriftssumme; eine Gutschrift wird ausgezahlt und nicht per SEPA eingezogen.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(textarea=True),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_PDF_LEGAL_FOOTER_TEXT,
            label="Rechtlicher Fußtext auf der Rechnung",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Text in der Fußzeile der Rechnung, z. B. Vorstand und Registergericht; darf leer bleiben.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(textarea=True),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_VAT_ID,
            label="USt-IdNr. der Organisation",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Wird auf der Rechnung ausgewiesen und ist für ZUGFeRD/Factur-X erforderlich.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_TAX_NUMBER,
            label="Steuernummer der Organisation",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Alternative zur USt-IdNr., darf leer bleiben.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_PDF_KIND,
            label="Rechnungsformat",
            datatype=TapirParameterDatatype.STRING,
            initial_value=INVOICE_PDF_KIND_ZUGFERD,
            description="ZUGFeRD erzeugt zusätzlich eine PDF/A-3b mit eingebetteten E-Rechnungsdaten; minimal erzeugt nur das normale PDF.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
            meta=ParameterMeta(options=OPTIONS_INVOICE_PDF_KIND),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_VALIDATE_RENDERED_PDF,
            label="Gerenderte Rechnungen validieren",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description="Wenn aktiv, wird jede gerenderte Rechnung an den Mustang-Validator geschickt und das Ergebnis geloggt. Braucht einen erreichbaren Mustang (siehe docker/mustang); ohne ihn wird nur gewarnt.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_BUYER_REFERENCE_ENABLED,
            label="Käuferreferenz (Buyer reference, BT-10) ausgeben",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description="Die Käuferreferenz ist in EN 16931 optional, XRechnung/PEPPOL verlangen sie "
            "aber (BR-DE-15, PEPPOL-EN16931-R003). Sie benennt die Bestellung oder das Konto des "
            "Käufers und erleichtert dem Empfänger die Zuordnung. Ist der Parameter aktiv, wird der "
            "Wert aus dem Parameter 'Buyer reference' unten als ram:BuyerReference in die "
            "ZUGFeRD-Datei geschrieben; das sichtbare PDF bleibt unverändert.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.INVOICE_BUYER_REFERENCE,
            label="Buyer reference (BT-10)",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{mitgliedsnummer}",
            description="Wert der Käuferreferenz; wirkt nur zusammen mit dem Parameter "
            "'Käuferreferenz (Buyer reference, BT-10) ausgeben'. Verfügbare Token: "
            "{mitgliedsnummer}, {rechnungsnummer}. Beispiel: '108-2026-0123'.",
            category=ParameterCategory.INVOICE,
            order_priority=order_priority,
        )
