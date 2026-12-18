import datetime

from tapir.wirgarten.utils import format_date


class ContractChangeMailTokenBuilder:
    @classmethod
    def format_change_valid_from(cls, change_date: datetime.date) -> str:
        return f"KW {change_date.isocalendar().week} ({format_date(change_date)})"
