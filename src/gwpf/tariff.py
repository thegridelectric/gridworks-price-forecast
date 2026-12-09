"""Delivery price per hour, read from the `residential.tou.tariff` word.

The service prices delivery under one tariff, Versant Rate A-1 "Home Eco
Rate with Bonus Meter": the registry's instance of the word, vendored
with the snapshot as `sema/samples/residential.tou.tariff.000.json`.
Every other reader of the word prices an hour from the same text, so the
forecast and the page agree hour by hour.

The reading is the word's. The hour starting at local wall-clock t is in
the rung whose window covers t on the day t falls on, where a holiday
takes the windows of HolidayReadAs, and in OffPeak when none does. Its
season is the one whose bounds contain t's month-day. Its delivery price
is the DeliveryPrices entry for that season and rung.

A word stating which tariff a market declares retires the fixed sample.
"""

from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from gwpf.sema.enums import DayOfWeek, HolidayObservance, TouPeriod
from gwpf.sema.property_format import UTCSeconds
from gwpf.sema.types import GregorianHoliday, ResidentialTouTariff, TouWindow

TARIFF_SAMPLE = (
    Path(__file__).parent / "sema" / "samples" / "residential.tou.tariff.000.json"
)

# Monday first, as datetime.weekday() counts.
WEEKDAYS = (
    DayOfWeek.Monday,
    DayOfWeek.Tuesday,
    DayOfWeek.Wednesday,
    DayOfWeek.Thursday,
    DayOfWeek.Friday,
    DayOfWeek.Saturday,
    DayOfWeek.Sunday,
)
LAST_ORDINAL = 5


def load_tariff(path: Path = TARIFF_SAMPLE) -> ResidentialTouTariff:
    """The tariff the service prices delivery under, decoded from its
    word's JSON."""
    return ResidentialTouTariff.from_bytes(path.read_bytes())


TARIFF = load_tariff()
TARIFF_TZ = ZoneInfo(TARIFF.timezone_str)


def resolve_holiday(rule: GregorianHoliday, year: int) -> date:
    """The date a holiday rule names in the given year, before any
    observance shift: its MonthDay, or its Ordinal-th Weekday of Month,
    where the ordinal 5 is the month's last such weekday."""
    if rule.month_day is not None:
        month, day = (int(part) for part in rule.month_day.split("-"))
        return date(year, month, day)
    assert (
        rule.month is not None and rule.weekday is not None and rule.ordinal is not None
    )
    first = date(year, rule.month, 1)
    offset = (WEEKDAYS.index(rule.weekday) - first.weekday()) % 7
    resolved = first + timedelta(days=offset + 7 * (rule.ordinal - 1))
    if rule.ordinal == LAST_ORDINAL and resolved.month != rule.month:
        resolved -= timedelta(days=7)
    return resolved


def observed(holiday: date, observance: HolidayObservance) -> date:
    """The day a holiday is observed when it falls on a weekend; Unknown
    moves nothing."""
    weekday = WEEKDAYS[holiday.weekday()]
    if observance is HolidayObservance.SundayToMonday and weekday is DayOfWeek.Sunday:
        return holiday + timedelta(days=1)
    if observance is HolidayObservance.SaturdayToFridaySundayToMonday:
        if weekday is DayOfWeek.Saturday:
            return holiday - timedelta(days=1)
        if weekday is DayOfWeek.Sunday:
            return holiday + timedelta(days=1)
    return holiday


def holidays(tariff: ResidentialTouTariff, year: int) -> frozenset[date]:
    """The tariff's holidays in the given year, as observed."""
    return frozenset(
        observed(resolve_holiday(rule, year), tariff.holiday_observance)
        for rule in tariff.holidays
    )


def window_covers(window: TouWindow, local: datetime) -> bool:
    """Whether the window's [Start, End) on the wall clock covers the
    local time; the day is the caller's test."""
    return window.start <= local.strftime("%H:%M") < window.end


def period_at(tariff: ResidentialTouTariff, local: datetime) -> TouPeriod:
    """The rung of the hour starting at a local wall-clock time."""
    if local.date() in holidays(tariff, local.year):
        day = tariff.holiday_read_as
    else:
        day = WEEKDAYS[local.weekday()]
    for schedule in tariff.periods:
        for window in schedule.windows:
            if day in window.days and window_covers(window, local):
                return schedule.period
    return TouPeriod.OffPeak


def season_at(tariff: ResidentialTouTariff, local: datetime) -> str:
    """The name of the season whose bounds contain the local time's
    month-day; a season whose End precedes its Start wraps the year."""
    month_day = local.strftime("%m-%d")
    for season in tariff.seasons:
        if season.start <= season.end:
            inside = season.start <= month_day <= season.end
        else:
            inside = month_day >= season.start or month_day <= season.end
        if inside:
            return season.name
    raise ValueError(f"{tariff.alias}: no season covers {month_day}")


def delivery_usd_per_mwh(
    tariff: ResidentialTouTariff, season: str, period: TouPeriod
) -> float:
    """The tariff's delivery price for a season and rung."""
    for price in tariff.delivery_prices:
        if price.season == season and price.period is period:
            return price.usd_per_mwh
    raise ValueError(f"{tariff.alias}: no delivery price for {season} {period.value}")


def delivery_price_times1000(hour_start_s: UTCSeconds) -> int:
    """Total-delivery price, times 1000 in USD/MWh, for the hour starting
    at the given time, under the service's tariff."""
    local = datetime.fromtimestamp(hour_start_s, TARIFF_TZ)
    usd_per_mwh = delivery_usd_per_mwh(
        TARIFF, season_at(TARIFF, local), period_at(TARIFF, local)
    )
    return round(usd_per_mwh * 1000)
