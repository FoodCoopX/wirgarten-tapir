import datetime

from tapir.generic_exports.exceptions import TemplateAlreadyExistsException
from tapir.generic_exports.models import AutomatedExportCycle, CsvExport, LocaleChoices
from tapir.generic_exports.services.member_column_provider import MemberColumnProvider
from tapir.generic_exports.services.member_segment_provider import MemberSegmentProvider


class TemplateCoopShareCancellations:
    ID = "coop_share_cancellations"
    NAME = "Gekündigte Genossenschaftsanteile zum Jahresende"
    DESCRIPTION = "Erzeugt jährlich am 1.1. eine CSV-Datei mit den zum 31.12. gekündigten Anteilen, ihrem Wert und der IBAN."

    @classmethod
    def create_exports(cls):
        if CsvExport.objects.filter(name=cls.NAME).exists():
            raise TemplateAlreadyExistsException(
                f'Ein CSV-Export mit dem Namen "{cls.NAME}" existiert bereits. Falls dieser neu erzeugt werden soll, bitte zuerst den alten Export-Eintrag aus der Liste löschen.'
            )

        column_names = {
            MemberColumnProvider.COLUMN_ID_MEMBER_NUMBER: "Mitgliedsnummer",
            MemberColumnProvider.COLUMN_ID_LAST_NAME: "Nachname",
            MemberColumnProvider.COLUMN_ID_FIRST_NAME: "Vorname",
            MemberColumnProvider.COLUMN_ID_FULL_ADDRESS: "Anschrift",
            MemberColumnProvider.COLUMN_ID_EMAIL_ADDRESS: "Mailadresse",
            MemberColumnProvider.COLUMN_ID_SHARE_QUANTITY_CANCELLED_IN_PREVIOUS_YEAR: "Gekündigte Anteile",
            MemberColumnProvider.COLUMN_ID_SHARE_VALUE_CANCELLED_IN_PREVIOUS_YEAR: "Wert gekündigte Anteile (€)",
            MemberColumnProvider.COLUMN_ID_SHARE_QUANTITY: "Verbleibende Anteile",
            MemberColumnProvider.COLUMN_ID_TERMINATION_DATE: "Austrittsdatum",
            MemberColumnProvider.COLUMN_ID_ACCOUNT_OWNER: "Kontoinhaber",
            MemberColumnProvider.COLUMN_ID_IBAN: "IBAN",
        }

        CsvExport.objects.create(
            name=cls.NAME,
            description=cls.DESCRIPTION,
            export_segment_id=MemberSegmentProvider.SEGMENT_ID_WITH_CANCELLED_SHARES_IN_PREVIOUS_YEAR,
            file_name="Gekuendigte_Anteile_Vorjahr.csv",
            automated_export_cycle=AutomatedExportCycle.YEARLY,
            automated_export_day=1,
            automated_export_hour=datetime.time(hour=9),
            separator=";",
            locale=LocaleChoices.DE,
            column_ids=list(column_names.keys()),
            custom_column_names=list(column_names.values()),
        )
