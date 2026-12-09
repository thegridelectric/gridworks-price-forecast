"""Delivery periods and prices by local wall-clock hour, read from the
vendored Versant A-1 instance of `residential.tou.tariff`."""

from datetime import date, datetime

from gwpf.sema.enums import HolidayObservance, TouPeriod
from gwpf.tariff import (
    TARIFF,
    TARIFF_TZ,
    delivery_price_times1000,
    delivery_usd_per_mwh,
    holidays,
    observed,
    period_at,
    resolve_holiday,
    season_at,
)

WINTER = "Winter"
NON_WINTER = "Non-Winter"


def at(year: int, month: int, day: int, hour: int) -> int:
    return int(datetime(year, month, day, hour, tzinfo=TARIFF_TZ).timestamp())


def local(year: int, month: int, day: int, hour: int) -> datetime:
    return datetime(year, month, day, hour, tzinfo=TARIFF_TZ)


def price(season: str, period: TouPeriod) -> int:
    return round(delivery_usd_per_mwh(TARIFF, season, period) * 1000)


def test_the_instance_is_versant_a1() -> None:
    assert TARIFF.alias == "versant.a1.home.eco.bonus"
    assert str(TARIFF_TZ) == "America/New_York"
    assert price(WINTER, TouPeriod.OnPeak) == 588_532
    assert price(NON_WINTER, TouPeriod.OnPeak) == 574_178
    assert price(WINTER, TouPeriod.Shoulder) == 64_429
    assert price(WINTER, TouPeriod.OffPeak) == 58_556


def test_weekday_windows_in_winter() -> None:
    # Tuesday 2026-01-20.
    on_peak = price(WINTER, TouPeriod.OnPeak)
    shoulder = price(WINTER, TouPeriod.Shoulder)
    off_peak = price(WINTER, TouPeriod.OffPeak)
    assert delivery_price_times1000(at(2026, 1, 20, 6)) == off_peak
    assert delivery_price_times1000(at(2026, 1, 20, 7)) == on_peak
    assert delivery_price_times1000(at(2026, 1, 20, 11)) == on_peak
    assert delivery_price_times1000(at(2026, 1, 20, 12)) == shoulder
    assert delivery_price_times1000(at(2026, 1, 20, 15)) == shoulder
    assert delivery_price_times1000(at(2026, 1, 20, 16)) == on_peak
    assert delivery_price_times1000(at(2026, 1, 20, 19)) == on_peak
    assert delivery_price_times1000(at(2026, 1, 20, 20)) == off_peak


def test_non_winter_on_peak_rate() -> None:
    # Tuesday 2026-10-20.
    assert delivery_price_times1000(at(2026, 10, 20, 8)) == price(
        NON_WINTER, TouPeriod.OnPeak
    )


def test_weekend_has_no_peak() -> None:
    # Saturday 2026-01-24.
    assert period_at(TARIFF, local(2026, 1, 24, 8)) is TouPeriod.Shoulder
    assert period_at(TARIFF, local(2026, 1, 24, 18)) is TouPeriod.Shoulder
    assert period_at(TARIFF, local(2026, 1, 24, 21)) is TouPeriod.OffPeak


def test_holiday_reads_as_sunday() -> None:
    # Thanksgiving 2026 is Thursday 2026-11-26: the hour OPS-726 reported.
    assert date(2026, 11, 26) in holidays(TARIFF, 2026)
    assert period_at(TARIFF, local(2026, 11, 26, 8)) is TouPeriod.Shoulder
    assert delivery_price_times1000(at(2026, 11, 26, 8)) == price(
        WINTER, TouPeriod.Shoulder
    )
    assert period_at(TARIFF, local(2026, 11, 26, 21)) is TouPeriod.OffPeak


def test_holiday_dates() -> None:
    assert holidays(TARIFF, 2026) == frozenset({
        date(2026, 1, 1),
        date(2026, 2, 16),
        date(2026, 4, 20),
        date(2026, 5, 25),
        date(2026, 7, 4),
        date(2026, 9, 7),
        date(2026, 10, 12),
        date(2026, 11, 11),
        date(2026, 11, 26),
        date(2026, 12, 25),
    })


def test_ordinal_five_is_the_last_weekday() -> None:
    memorial_day = next(rule for rule in TARIFF.holidays if rule.name == "Memorial Day")
    # May 2026 has four Mondays; May 2027 has five.
    assert resolve_holiday(memorial_day, 2026) == date(2026, 5, 25)
    assert resolve_holiday(memorial_day, 2027) == date(2027, 5, 31)


def test_observance_shifts() -> None:
    saturday = date(2026, 7, 4)
    sunday = date(2027, 12, 26)
    assert observed(saturday, HolidayObservance.Unknown) == saturday
    assert observed(saturday, HolidayObservance.NoShift) == saturday
    assert observed(saturday, HolidayObservance.SundayToMonday) == saturday
    assert observed(sunday, HolidayObservance.SundayToMonday) == date(2027, 12, 27)
    assert observed(saturday, HolidayObservance.SaturdayToFridaySundayToMonday) == date(
        2026, 7, 3
    )
    assert observed(sunday, HolidayObservance.SaturdayToFridaySundayToMonday) == date(
        2027, 12, 27
    )


def test_seasons_wrap_the_year() -> None:
    assert season_at(TARIFF, local(2026, 11, 1, 0)) == WINTER
    assert season_at(TARIFF, local(2026, 12, 31, 23)) == WINTER
    assert season_at(TARIFF, local(2027, 1, 1, 0)) == WINTER
    assert season_at(TARIFF, local(2027, 2, 28, 12)) == WINTER
    assert season_at(TARIFF, local(2028, 2, 29, 12)) == WINTER
    assert season_at(TARIFF, local(2027, 3, 1, 0)) == NON_WINTER
    assert season_at(TARIFF, local(2027, 10, 31, 23)) == NON_WINTER
