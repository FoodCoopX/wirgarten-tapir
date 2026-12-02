import datetime
import unicodedata
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.validators import DecimalValidator, MinValueValidator

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from tapir.configuration.parameter import get_parameter_value
from tapir.utils.exceptions import TapirDataImportException
from tapir.wirgarten.parameter_keys import ParameterKeys


class DataImportUtils:
    @staticmethod
    def clean_field_name(s: str) -> str:
        # Remove common invisible characters and normalize
        # - BOM (\ufeff), zero-width spaces (\u200b, \u200c, \u200d), word joiner (\u2060)
        # - Non-breaking space (\u00a0) -> regular space
        s = (
            s.replace("\ufeff", "")
            .replace("\u200b", "")
            .replace("\u200c", "")
            .replace("\u200d", "")
            .replace("\u2060", "")
            .replace("\xa0", " ")
        )
        s = unicodedata.normalize("NFKC", s)
        return s.strip()

    @staticmethod
    def normalize_cell(v):
        if v is None:
            return ""
        if isinstance(v, str):
            return v.strip()
        return v

    @classmethod
    def safe_int(cls, v, default=0):
        v = cls.normalize_cell(v)
        try:
            return int(v)
        except (TypeError, ValueError):
            return default

    @classmethod
    def parse_member_number(cls, value: str | None, cache: dict) -> int | None:
        value = cls.normalize_cell(value)
        if value == "":
            return None

        prefix = get_parameter_value(ParameterKeys.MEMBER_NUMBER_PREFIX, cache=cache)
        try:
            return int(value.removeprefix(prefix))
        except ValueError:
            raise TapirDataImportException(f"Invalid member number: '{value}'")

    @classmethod
    def safe_float(cls, v, default=0.0):
        v = cls.normalize_cell(v)
        try:
            return float(v)
        except (TypeError, ValueError):
            return default

    @classmethod
    def safe_bool(cls, v):
        v = cls.normalize_cell(v)
        if v == "":
            return None
        s = str(v).strip().lower()
        return s in {"1", "true", "yes", "ja", "j", "y", "x"}

    @classmethod
    def to_date(cls, v):
        v = cls.normalize_cell(v)
        if not v:
            return None
        d = parse_date(v)
        for format in ["%d.%m.%Y", "%d/%m/%Y", "%d.%m.%y", "%d/%m/%y"]:
            try:
                d = datetime.date.strptime(v, format)
            except ValueError:
                continue
            break
        return d

    @classmethod
    def to_datetime_from_date(cls, v, hour=12, minute=0, tz=None):
        # Interpret a date string as a datetime at given hour in the provided/current tz
        d = cls.to_date(v)
        if not d:
            return None
        tzinfo = tz or timezone.get_current_timezone()
        return timezone.make_aware(
            datetime.datetime(d.year, d.month, d.day, hour, minute), tzinfo
        )

    @classmethod
    def to_datetime(cls, v):
        v = cls.normalize_cell(v)
        if not v:
            return None
        # Try parse full datetime first, then date-only
        dt = parse_datetime(v)
        if dt is None:
            return cls.to_datetime_from_date(v)
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        return dt

    @staticmethod
    def update_if_diff(obj, field, new_val):
        if new_val == getattr(obj, field):
            return False
        setattr(obj, field, new_val)
        return True

    @classmethod
    def is_cell_filled(cls, row: dict, column: str):
        return cls.normalize_cell(row.get(column)) != ""

    @classmethod
    def get_value_or_default(
        cls,
        row: dict,
        column: str,
        converter,
        current_value,
        default,
        use_default: bool,
    ):
        if cls.is_cell_filled(row=row, column=column):
            return converter(row.get(column))
        if current_value is not None:
            return current_value
        return default if use_default else None

    @staticmethod
    def is_row_empty(row: dict):
        return not any(DataImportUtils.normalize_cell(v) for v in row.values())

    @staticmethod
    def parse_amount(row: dict[str, str], column: str) -> Decimal:
        value = DataImportUtils.normalize_cell(row.get(column))
        try:
            amount = Decimal(str(value).replace(",", ".") or "0")
        except InvalidOperation as error:
            raise ValidationError(f"Ungültiger Betrag in {column}.") from error
        DecimalValidator(8, 2)(amount)
        MinValueValidator(Decimal("0"))(amount)
        return amount
