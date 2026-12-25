"""Citirea opțiunilor intrării (TVA, prețuri pe perioade, fereastră de autocitire)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from .calc import PriceRow, sort_prices
from .const import (
    CONF_FROM,
    CONF_PRICE,
    CONF_PRICES,
    CONF_VAT,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    DEFAULT_VAT,
    DEFAULT_WINDOW_END,
    DEFAULT_WINDOW_START,
)


def parse_prices(options: Mapping[str, Any]) -> list[PriceRow]:
    """Rândurile de preț valide, sortate după dată; cele corupte se ignoră."""
    rows: list[PriceRow] = []
    for raw in options.get(CONF_PRICES, []) or []:
        try:
            rows.append(
                PriceRow(
                    date.fromisoformat(str(raw[CONF_FROM])), float(raw[CONF_PRICE])
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return sort_prices(rows)


def vat_percent(options: Mapping[str, Any]) -> float:
    try:
        return float(options.get(CONF_VAT, DEFAULT_VAT))
    except (TypeError, ValueError):
        return DEFAULT_VAT


def window(options: Mapping[str, Any]) -> tuple[int, int]:
    try:
        return (
            int(options.get(CONF_WINDOW_START, DEFAULT_WINDOW_START)),
            int(options.get(CONF_WINDOW_END, DEFAULT_WINDOW_END)),
        )
    except (TypeError, ValueError):
        return DEFAULT_WINDOW_START, DEFAULT_WINDOW_END
