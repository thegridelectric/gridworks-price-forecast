import re
import uuid
from datetime import UTC, datetime
from typing import Annotated

from pydantic import BeforeValidator, Field, StrictFloat, StrictInt


# --- patterns ---
HH_MM_PATTERN = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")

HTTPS_URL_PATTERN = re.compile(r"^https://[^\s]+$")

IANA_TIMEZONE_STR_PATTERN = re.compile(r"^[A-Za-z_]+(/[A-Za-z0-9_+-]+){0,2}$")

ISO_DATE_PATTERN = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$")

LEFT_RIGHT_DOT_PATTERN = re.compile(r"^[a-z][a-z0-9]*(\.[a-z0-9]+)*$")

MONTH_DAY_PATTERN = re.compile(r"^(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$")

UUID4_STR_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)


# --- methods ---
def is_hh_mm(v: str) -> str:
    if not isinstance(v, str):
        raise ValueError(f"<{v}>: hh.mm must be a string.")

    if not HH_MM_PATTERN.fullmatch(v):
        raise ValueError(f"<{v}>: Fails hh.mm format.")

    return v


def is_https_url(v: str) -> str:
    if not isinstance(v, str):
        raise ValueError(f"<{v}>: https.url must be a string.")

    if not HTTPS_URL_PATTERN.fullmatch(v):
        raise ValueError(f"<{v}>: Fails https.url format.")

    return v


def is_iana_timezone_str(v: str) -> str:
    if not isinstance(v, str):
        raise ValueError(f"<{v}>: iana.timezone.str must be a string.")

    if not IANA_TIMEZONE_STR_PATTERN.fullmatch(v):
        raise ValueError(f"<{v}>: Fails iana.timezone.str format.")

    return v


def is_iso_date(v: str) -> str:
    if not isinstance(v, str):
        raise ValueError(f"<{v}>: iso.date must be a string.")

    if not ISO_DATE_PATTERN.fullmatch(v):
        raise ValueError(f"<{v}>: Fails iso.date format.")

    return v


def is_left_right_dot(v: str) -> str:
    if not isinstance(v, str):
        raise ValueError(f"<{v}>: LeftRightDot must be a string.")

    if not LEFT_RIGHT_DOT_PATTERN.fullmatch(v):
        raise ValueError(f"<{v}>: Fails LeftRightDot format.")

    return v


def is_month_day(v: str) -> str:
    if not isinstance(v, str):
        raise ValueError(f"<{v}>: month.day must be a string.")

    if not MONTH_DAY_PATTERN.fullmatch(v):
        raise ValueError(f"<{v}>: Fails month.day format.")

    return v


def is_month_number(v: int) -> int:
    if not isinstance(v, int):
        raise TypeError("Not an int!")
    if v < 1 or v > 12:
        raise ValueError(f"{v} must be a month of the year, 1 through 12")
    return v


def is_month_weekday_ordinal(v: int) -> int:
    if not isinstance(v, int):
        raise TypeError("Not an int!")
    if v < 1 or v > 5:
        raise ValueError(
            f"{v} must be an occurrence of a weekday in a month, 1 through 5"
        )
    return v


def is_utc_milliseconds(v: int) -> int:
    if not isinstance(v, int):
        raise TypeError("Not an int!")
    start_date = datetime(2000, 1, 1, tzinfo=UTC)
    end_date = datetime(3000, 1, 1, tzinfo=UTC)

    start_timestamp_ms = int(start_date.timestamp() * 1000)
    end_timestamp_ms = int(end_date.timestamp() * 1000)

    if v < start_timestamp_ms:
        raise ValueError(f"{v} must be after Jan 1 2000")
    if v > end_timestamp_ms:
        raise ValueError(f"{v} must be before Jan 1 3000")
    return v


def is_utc_seconds(v: int) -> int:
    if not isinstance(v, int):
        raise ValueError("Not an int!")
    start_date = datetime(2000, 1, 1, tzinfo=UTC)
    end_date = datetime(3000, 1, 1, tzinfo=UTC)

    start_timestamp = int(start_date.timestamp())
    end_timestamp = int(end_date.timestamp())

    if v < start_timestamp:
        raise ValueError(f"{v}: Fails UTCSeconds format! Must be after Jan 1 2000")
    if v > end_timestamp:
        raise ValueError(f"{v}: Fails UTCSeconds format! Must be before Jan 1 3000")
    return v


def is_uuid4_str(v: str) -> str:
    if not isinstance(v, str):
        raise ValueError(f"<{v}>: uuid4.str must be a string.")

    if not UUID4_STR_PATTERN.fullmatch(v):
        raise ValueError(f"<{v}>: Fails uuid4.str format.")

    try:
        u = uuid.UUID(v)
    except Exception as e:
        raise ValueError(f"Invalid UUID4: {v}  <{e}>") from e
    if u.version != 4:
        raise ValueError(
            f"{v} is valid uid, but of version {u.version}. Fails UuidCanonicalTextual"
        )
    return str(u)


# --- annotated types ---
HhMm = Annotated[
    str,
    BeforeValidator(is_hh_mm),
]

HttpsUrl = Annotated[
    str,
    BeforeValidator(is_https_url),
]

IanaTimezoneStr = Annotated[
    str,
    BeforeValidator(is_iana_timezone_str),
]

IsoDate = Annotated[
    str,
    BeforeValidator(is_iso_date),
]

LeftRightDot = Annotated[
    str,
    BeforeValidator(is_left_right_dot),
]

MonthDay = Annotated[
    str,
    BeforeValidator(is_month_day),
]

MonthNumber = Annotated[
    StrictInt,
    Field(ge=1, le=12),
]

MonthWeekdayOrdinal = Annotated[
    StrictInt,
    Field(ge=1, le=5),
]

PositiveFloat = Annotated[
    StrictFloat,
    Field(gt=0),
]

UTCMilliseconds = Annotated[
    int,
    BeforeValidator(is_utc_milliseconds),
]

UTCSeconds = Annotated[
    int,
    BeforeValidator(is_utc_seconds),
]

UUID4Str = Annotated[
    str,
    BeforeValidator(is_uuid4_str),
]
