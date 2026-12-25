"""Calcul pur (fără Home Assistant): consum, kWh și cost estimat.

Toate funcțiile întorc ``None`` când o valoare lipsește sau nu are sens
(de exemplu index nou mai mic decât cel vechi). Nu se face niciodată clamp la 0.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class PriceRow:
    """Preț fără TVA (lei/kWh), valabil de la ``start`` până la următorul rând."""

    start: date
    price: float


@dataclass(frozen=True)
class Segment:
    """Zilele din perioada facturată care cad pe un anumit rând de preț."""

    start: date
    price: float
    days: int


@dataclass(frozen=True)
class Estimate:
    """Rezultatul complet al unui calcul."""

    consumption_m3: float | None
    consumption_kwh: float | None
    days: int | None
    avg_price: float | None
    cost_ex_vat: float | None
    cost_inc_vat: float | None
    segments: tuple[Segment, ...]


def consumption_m3(old_index: float | None, new_index: float | None) -> float | None:
    """Consum în m³; ``None`` dacă lipsește un index sau diferența e negativă."""
    if old_index is None or new_index is None:
        return None
    diff = round(new_index - old_index, 3)
    return diff if diff >= 0 else None


def consumption_kwh(m3: float | None, pcs: float | None) -> float | None:
    """Energie în kWh = m³ × putere calorifică superioară (kWh/m³)."""
    if m3 is None or pcs is None or pcs <= 0:
        return None
    return round(m3 * pcs, 3)


def period_days(old_date: date | None, new_date: date | None) -> int | None:
    """Zilele perioadei, cu ambele capete incluse (30.10–03.12 = 35 de zile)."""
    if old_date is None or new_date is None or new_date < old_date:
        return None
    return (new_date - old_date).days + 1


def sort_prices(rows: Iterable[PriceRow]) -> list[PriceRow]:
    return sorted(rows, key=lambda r: r.start)


def split_by_price(
    old_date: date, new_date: date, rows: Iterable[PriceRow]
) -> list[Segment]:
    """Împarte zilele perioadei pe rândurile de preț.

    O zi folosește ultimul rând cu ``start`` <= ziua respectivă; zilele de
    dinaintea primului rând folosesc primul rând.
    """
    ordered = sort_prices(rows)
    if not ordered or new_date < old_date:
        return []
    # Aritmetică pe zile ordinale: O(rânduri), fără buclă pe zile (date extreme).
    first, last = old_date.toordinal(), new_date.toordinal()
    counts: list[int] = []
    for i, row in enumerate(ordered):
        lo = first if i == 0 else max(first, row.start.toordinal())
        hi = (
            last
            if i + 1 == len(ordered)
            else min(last, ordered[i + 1].start.toordinal() - 1)
        )
        counts.append(max(0, hi - lo + 1))
    return [
        Segment(row.start, row.price, n) for row, n in zip(ordered, counts) if n > 0
    ]


def estimate(
    old_index: float | None,
    new_index: float | None,
    old_date: date | None,
    new_date: date | None,
    pcs: float | None,
    prices: Iterable[PriceRow],
    vat_percent: float,
) -> Estimate:
    """Calculează consumul și costul estimat (fără și cu TVA)."""
    m3 = consumption_m3(old_index, new_index)
    kwh = consumption_kwh(m3, pcs)
    days = period_days(old_date, new_date)
    segments: list[Segment] = []
    if old_date is not None and new_date is not None and days is not None:
        segments = split_by_price(old_date, new_date, prices)

    avg_price: float | None = None
    cost_ex: float | None = None
    cost_inc: float | None = None
    if segments and days:
        weighted = sum(s.price * s.days for s in segments)
        avg_price = round(weighted / days, 5)
        if kwh is not None:
            raw_ex = kwh / days * weighted
            cost_ex = round(raw_ex, 2)
            cost_inc = round(raw_ex * (1 + vat_percent / 100), 2)

    return Estimate(
        consumption_m3=m3,
        consumption_kwh=kwh,
        days=days,
        avg_price=avg_price,
        cost_ex_vat=cost_ex,
        cost_inc_vat=cost_inc,
        segments=tuple(segments),
    )


def window_open(day_of_month: int, start: int, end: int) -> bool:
    """Fereastra de autocitire e deschisă; acoperă și trecerea peste sfârșit de lună."""
    if start <= end:
        return start <= day_of_month <= end
    return day_of_month >= start or day_of_month <= end
