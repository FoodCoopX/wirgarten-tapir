import typing

from django.core.validators import (
    MaxLengthValidator,
    MaxValueValidator,
    MinValueValidator,
)

from tapir.configuration.models import TapirParameterDatatype
from tapir.configuration.parameter import ParameterMeta
from tapir.invoice.services.invoice_number_pattern_validator import (
    InvoiceNumberPatternValidator,
)
from tapir.wirgarten.constants import ParameterCategory
from tapir.wirgarten.parameter_keys import ParameterKeys

if typing.TYPE_CHECKING:
    from tapir.wirgarten.parameters import (
        ParameterDefinitions,
    )


class ParameterDefinitionsInvoice:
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
            key=ParameterKeys.INVOICE_ASSOCIATION_MEMBERSHIP_SEPARATE_INVOICE,
            label="Vereinsbeiträge als Einzelrechnung",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description="Wenn aktiv, bekommen Vereinsbeiträge eine eigene Rechnung; sonst stehen sie mit den Produktverträgen auf einer Rechnung. Genossenschaftsanteile haben immer eine eigene Rechnung.",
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
            description="Wird auf der Rechnung ausgewiesen.",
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
