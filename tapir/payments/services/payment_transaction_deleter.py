from django.db.models import QuerySet

from tapir.wirgarten.models import ExportedFile, PaymentTransaction


class PaymentTransactionDeleter:
    @classmethod
    def delete_with_files(cls, transactions: QuerySet[PaymentTransaction]) -> None:
        file_ids = set(transactions.values_list("csv_file_id", flat=True)) | set(
            transactions.filter(xml_file__isnull=False).values_list(
                "xml_file_id", flat=True
            )
        )
        transactions.delete()
        ExportedFile.objects.filter(id__in=file_ids).delete()
