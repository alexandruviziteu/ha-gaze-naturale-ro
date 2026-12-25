"""Teste pentru calculul pur; toate valorile sunt fictive sau din cazul de validare."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from custom_components.gaze_naturale_ro import calc
from custom_components.gaze_naturale_ro.calc import PriceRow

PRICES = [
    PriceRow(date(2026, 10, 30), 0.25112),
    PriceRow(date(2026, 11, 1), 0.26214),
    PriceRow(date(2026, 12, 1), 0.23997),
]


def test_validation_case() -> None:
    """Cazul de validare obligatoriu din design, secțiunea 3."""
    e = calc.estimate(
        3239, 3308, date(2026, 10, 30), date(2026, 12, 3), 10.830, PRICES, 21
    )
    assert e.consumption_m3 == 69
    assert e.consumption_kwh == pytest.approx(747.27, abs=0.005)
    assert e.days == 35
    assert [(s.days) for s in e.segments] == [2, 30, 3]
    assert e.cost_ex_vat == 194.00
    assert e.cost_inc_vat == 234.74


def test_consumption_negative_or_missing_is_none() -> None:
    assert calc.consumption_m3(100, 90) is None
    assert calc.consumption_m3(None, 90) is None
    assert calc.consumption_m3(100, None) is None
    assert calc.consumption_m3(100, 100) == 0


def test_consumption_float_noise_is_rounded() -> None:
    assert calc.consumption_m3(3239.123, 3308.456) == 69.333


def test_kwh_needs_positive_pcs() -> None:
    assert calc.consumption_kwh(10, 0) is None
    assert calc.consumption_kwh(10, None) is None
    assert calc.consumption_kwh(None, 10.83) is None
    assert calc.consumption_kwh(0, 10.83) == 0


def test_period_days_inclusive_and_invalid() -> None:
    assert calc.period_days(date(2026, 1, 1), date(2026, 1, 1)) == 1
    assert calc.period_days(date(2026, 1, 2), date(2026, 1, 1)) is None
    assert calc.period_days(None, date(2026, 1, 1)) is None


def test_days_before_first_row_use_first_row() -> None:
    segs = calc.split_by_price(date(2026, 10, 1), date(2026, 10, 31), PRICES)
    assert [(s.start, s.days) for s in segs] == [(date(2026, 10, 30), 31)]


def test_unsorted_rows_are_sorted() -> None:
    segs = calc.split_by_price(
        date(2026, 10, 30), date(2026, 12, 3), list(reversed(PRICES))
    )
    assert [s.days for s in segs] == [2, 30, 3]


def test_no_prices_gives_no_cost() -> None:
    e = calc.estimate(1, 2, date(2026, 1, 1), date(2026, 1, 10), 10.0, [], 21)
    assert e.consumption_kwh == 10.0
    assert e.cost_ex_vat is None and e.avg_price is None and e.segments == ()


def test_missing_dates_give_no_cost_but_keep_consumption() -> None:
    e = calc.estimate(1, 2, None, None, 10.0, PRICES, 21)
    assert e.consumption_m3 == 1 and e.consumption_kwh == 10.0
    assert e.days is None and e.cost_inc_vat is None


def test_zero_consumption_costs_zero() -> None:
    e = calc.estimate(5, 5, date(2026, 11, 1), date(2026, 11, 30), 10.83, PRICES, 21)
    assert e.cost_ex_vat == 0 and e.cost_inc_vat == 0


def test_average_price_is_weighted_by_days() -> None:
    e = calc.estimate(
        None, None, date(2026, 10, 30), date(2026, 12, 3), None, PRICES, 21
    )
    assert e.avg_price == pytest.approx(0.25961, abs=1e-5)
    assert e.cost_ex_vat is None


def test_vat_applies() -> None:
    e = calc.estimate(0, 10, date(2026, 11, 1), date(2026, 11, 10), 10.0, PRICES, 9)
    assert e.cost_ex_vat == pytest.approx(100 * 0.26214, abs=0.005)
    assert e.cost_inc_vat == pytest.approx(100 * 0.26214 * 1.09, abs=0.005)


@pytest.mark.parametrize(
    ("day", "start", "end", "expected"),
    [
        (24, 25, 29, False),
        (25, 25, 29, True),
        (29, 25, 29, True),
        (30, 25, 29, False),
        (28, 28, 3, True),
        (2, 28, 3, True),
        (3, 28, 3, True),
        (4, 28, 3, False),
        (15, 28, 3, False),
        (1, 1, 31, True),
    ],
)
def test_window(day: int, start: int, end: int, expected: bool) -> None:
    assert calc.window_open(day, start, end) is expected


def test_last_representable_date_does_not_crash() -> None:
    rows = [PriceRow(date(2026, 1, 1), 0.25)]
    segs = calc.split_by_price(date(2026, 1, 1), date(9999, 12, 31), rows)
    assert (
        sum(s.days for s in segs)
        == date(9999, 12, 31).toordinal() - date(2026, 1, 1).toordinal() + 1
    )


def test_absurd_range_is_fast() -> None:
    import time

    rows = [PriceRow(date(2026, 1, 1), 0.25), PriceRow(date(2030, 1, 1), 0.3)]
    t = time.perf_counter()
    segs = calc.split_by_price(date(1, 1, 1), date(9999, 12, 31), rows)
    assert time.perf_counter() - t < 0.1
    assert sum(s.days for s in segs) == 3652059


def test_split_matches_day_by_day_reference() -> None:
    import random

    rng = random.Random(7)
    for _ in range(300):
        base = date(2025, 1, 1)
        rows = [
            PriceRow(
                base.replace(year=2025) + timedelta(days=rng.randint(-20, 120)),
                rng.random(),
            )
            for _ in range(rng.randint(1, 5))
        ]
        old = base + timedelta(days=rng.randint(0, 60))
        new = old + timedelta(days=rng.randint(0, 90))
        got: dict[date, int] = {}
        for seg in calc.split_by_price(old, new, rows):
            got[seg.start] = got.get(seg.start, 0) + seg.days
        ordered = calc.sort_prices(rows)
        expected: dict[date, int] = {}
        day = old
        while day <= new:
            cand = [r for r in ordered if r.start <= day] or [ordered[0]]
            expected[cand[-1].start] = expected.get(cand[-1].start, 0) + 1
            day += timedelta(days=1)
        assert got == expected
