"""Teste de acceptare (Vlad): referință independentă, scenariu complet, limite.

Toate valorile sunt fictive. Referința de calcul e scrisă separat de ``calc.py``
(zi cu zi, fără ``split_by_price``), ca un defect în calc să nu fie reprodus aici.
"""

from __future__ import annotations

import logging
import random
from datetime import date, timedelta

import pytest
import voluptuous as vol
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from voluptuous import MultipleInvalid

from custom_components.gaze_naturale_ro import calc
from custom_components.gaze_naturale_ro.const import (
    CONF_FROM,
    CONF_PRICE,
    CONF_PRICES,
    CONF_VAT,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    DOMAIN,
)

from .conftest import PRICES, eid, setup_entry


def reference_cost(
    old_index: float,
    new_index: float,
    old_date: date,
    new_date: date,
    pcs: float,
    rows: list[tuple[date, float]],
    vat: float,
) -> tuple[float, float, float]:
    """(kWh, cost fără TVA, cost cu TVA) calculate zi cu zi."""
    kwh = (new_index - old_index) * pcs
    rows = sorted(rows)
    days = (new_date - old_date).days + 1
    total = 0.0
    for offset in range(days):
        day = old_date + timedelta(days=offset)
        price = rows[0][1]
        for start, value in rows:
            if start <= day:
                price = value
        total += price
    ex = kwh / days * total
    return kwh, ex, ex * (1 + vat / 100)


def test_reference_matches_validation_case() -> None:
    kwh, ex, inc = reference_cost(
        3239,
        3308,
        date(2026, 10, 30),
        date(2026, 12, 3),
        10.83,
        [(date.fromisoformat(p[CONF_FROM]), p[CONF_PRICE]) for p in PRICES],
        21,
    )
    assert round(kwh, 2) == 747.27
    assert round(ex, 2) == 194.00
    assert round(inc, 2) == 234.74


def test_random_cases_match_reference() -> None:
    rng = random.Random(20261225)
    for _ in range(300):
        old_idx = round(rng.uniform(0, 50_000), 3)
        used = round(rng.uniform(0, 900), 3)
        start = date(2026, 1, 1) + timedelta(days=rng.randrange(0, 700))
        length = rng.randrange(0, 120)
        end = start + timedelta(days=length)
        n_rows = rng.randrange(1, 6)
        rows = [
            (
                date(2026, 1, 1) + timedelta(days=rng.randrange(-30, 800)),
                round(rng.uniform(0.05, 0.6), 5),
            )
            for _ in range(n_rows)
        ]
        # fără date duplicate (ar fi înlocuite de options flow)
        rows = list({r[0]: r for r in rows}.values())
        pcs = round(rng.uniform(9.5, 12.0), 3)
        vat = rng.choice([0.0, 9.0, 11.0, 21.0])
        est = calc.estimate(
            old_idx,
            round(old_idx + used, 3),
            start,
            end,
            pcs,
            [calc.PriceRow(d, p) for d, p in rows],
            vat,
        )
        kwh, ex, inc = reference_cost(
            old_idx, round(old_idx + used, 3), start, end, pcs, rows, vat
        )
        assert est.days == length + 1
        assert sum(s.days for s in est.segments) == est.days
        assert est.consumption_kwh == pytest.approx(kwh, abs=0.002)
        assert est.cost_ex_vat == pytest.approx(ex, abs=0.011)
        assert est.cost_inc_vat == pytest.approx(inc, abs=0.011)
        assert est.avg_price is not None and est.consumption_kwh is not None
        # prețul mediu e rotunjit la 5 zecimale: eroarea crește cu kWh
        assert est.avg_price * est.consumption_kwh == pytest.approx(
            est.cost_ex_vat, abs=0.02 + est.consumption_kwh * 1e-5
        )


# ---------------------------------------------------------------- helpers UI


async def _num(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )


async def _date(hass: HomeAssistant, entity_id: str, value: str) -> None:
    await hass.services.async_call(
        "date", "set_value", {"entity_id": entity_id, "date": value}, blocking=True
    )


def _st(hass: HomeAssistant, entry: MockConfigEntry, platform: str, key: str):
    state = hass.states.get(eid(hass, entry, platform, key))
    assert state is not None
    return state


async def _fill(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    old: float,
    new: float,
    d_old: str,
    d_new: str,
) -> None:
    await _num(hass, eid(hass, entry, "number", "old_index"), old)
    await _num(hass, eid(hass, entry, "number", "new_index"), new)
    await _date(hass, eid(hass, entry, "date", "old_date"), d_old)
    await _date(hass, eid(hass, entry, "date", "new_date"), d_new)


async def _press(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": eid(hass, entry, "button", "close_period")},
        blocking=True,
    )


# ------------------------------------------------------------ scenariu complet


async def test_two_periods_with_close_button_and_restart(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Perioada 1 (cazul din factură) → Închide perioada → perioada 2 → repornire."""
    caplog.set_level(logging.DEBUG, logger="custom_components.gaze_naturale_ro")
    await setup_entry(hass, entry)
    await _fill(hass, entry, 3239, 3308, "2026-10-30", "2026-12-03")
    assert float(_st(hass, entry, "sensor", "cost_inc_vat").state) == 234.74

    await _press(hass, entry)
    assert float(_st(hass, entry, "number", "old_index").state) == 3308
    assert _st(hass, entry, "date", "old_date").state == "2026-12-03"
    # indexul nou rămâne, deci consumul devine 0 pe o perioadă de o zi
    assert float(_st(hass, entry, "number", "new_index").state) == 3308
    assert float(_st(hass, entry, "sensor", "consumption_m3").state) == 0
    assert float(_st(hass, entry, "sensor", "cost_inc_vat").state) == 0
    assert _st(hass, entry, "sensor", "days").state == "1"

    # perioada 2: 3308 → 3395,5 între 03.12 și 04.01 (prețul 0,23997 de la 01.12)
    await _num(hass, eid(hass, entry, "number", "new_index"), 3395.5)
    await _date(hass, eid(hass, entry, "date", "new_date"), "2027-01-04")
    kwh, ex, inc = reference_cost(
        3308,
        3395.5,
        date(2026, 12, 3),
        date(2027, 1, 4),
        10.83,
        [(date.fromisoformat(p[CONF_FROM]), p[CONF_PRICE]) for p in PRICES],
        21,
    )
    assert float(_st(hass, entry, "sensor", "consumption_m3").state) == 87.5
    assert float(_st(hass, entry, "sensor", "consumption_kwh").state) == pytest.approx(
        kwh, abs=0.01
    )
    assert float(_st(hass, entry, "sensor", "cost_ex_vat").state) == pytest.approx(
        ex, abs=0.01
    )
    assert float(_st(hass, entry, "sensor", "cost_inc_vat").state) == pytest.approx(
        inc, abs=0.01
    )
    assert _st(hass, entry, "sensor", "days").state == "33"

    # repornire: descărcare + reîncărcare fără să trecem prin salvarea întârziată
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert float(_st(hass, entry, "number", "old_index").state) == 3308
    assert float(_st(hass, entry, "number", "new_index").state) == 3395.5
    assert _st(hass, entry, "date", "new_date").state == "2027-01-04"
    assert float(_st(hass, entry, "sensor", "cost_inc_vat").state) == pytest.approx(
        inc, abs=0.01
    )
    # singurul avertisment admis: notificarea HA „integrare custom” (loader)
    assert [
        r
        for r in caplog.records
        if r.levelno >= logging.WARNING and r.name != "homeassistant.loader"
    ] == []


async def test_close_button_twice_is_idempotent(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _fill(hass, entry, 100, 150, "2026-11-01", "2026-12-01")
    await _press(hass, entry)
    await _press(hass, entry)
    assert float(_st(hass, entry, "number", "old_index").state) == 150
    assert float(_st(hass, entry, "number", "new_index").state) == 150
    assert _st(hass, entry, "date", "old_date").state == "2026-12-01"


async def test_button_with_only_index_raises(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _num(hass, eid(hass, entry, "number", "new_index"), 10)
    with pytest.raises(ServiceValidationError):
        await _press(hass, entry)
    assert _st(hass, entry, "number", "old_index").state == "unknown"


# ---------------------------------------------------------------------- limite


@pytest.mark.parametrize("value", [-0.001, -5, 100_000_000])
async def test_index_out_of_range_rejected(
    hass: HomeAssistant, entry: MockConfigEntry, value: float
) -> None:
    await setup_entry(hass, entry)
    with pytest.raises((ValueError, MultipleInvalid, ServiceValidationError)):
        await _num(hass, eid(hass, entry, "number", "old_index"), value)
    assert _st(hass, entry, "number", "old_index").state == "unknown"


@pytest.mark.parametrize("value", [0, 0.5, 21])
async def test_pcs_out_of_range_rejected(
    hass: HomeAssistant, entry: MockConfigEntry, value: float
) -> None:
    await setup_entry(hass, entry)
    with pytest.raises((ValueError, MultipleInvalid, ServiceValidationError)):
        await _num(hass, eid(hass, entry, "number", "pcs"), value)
    assert _st(hass, entry, "number", "pcs").state == "10.83"


async def test_index_keeps_three_decimals(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _fill(hass, entry, 3239.123, 3308.456, "2026-10-30", "2026-12-03")
    assert float(_st(hass, entry, "sensor", "consumption_m3").state) == 69.333


async def test_same_day_period_counts_one_day(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _fill(hass, entry, 10, 12, "2026-12-05", "2026-12-05")
    assert _st(hass, entry, "sensor", "days").state == "1"
    assert float(_st(hass, entry, "sensor", "cost_ex_vat").state) == round(
        2 * 10.83 * 0.23997, 2
    )


async def test_dates_reversed_keep_consumption_but_no_cost(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _fill(hass, entry, 100, 130, "2026-12-10", "2026-12-01")
    assert float(_st(hass, entry, "sensor", "consumption_m3").state) == 30
    for key in ("days", "cost_ex_vat", "cost_inc_vat", "avg_price"):
        assert _st(hass, entry, "sensor", key).state == "unknown"


async def test_zero_vat_makes_costs_equal(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_VAT: 0.0}
    )
    await setup_entry(hass, entry)
    await _fill(hass, entry, 3239, 3308, "2026-10-30", "2026-12-03")
    assert (
        _st(hass, entry, "sensor", "cost_ex_vat").state
        == _st(hass, entry, "sensor", "cost_inc_vat").state
        == "194.0"
    )


async def test_new_price_row_inside_period_changes_cost(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _fill(hass, entry, 3239, 3308, "2026-10-30", "2026-12-03")
    before = float(_st(hass, entry, "sensor", "cost_ex_vat").state)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_price"}
    )
    await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_FROM: "2026-11-20", CONF_PRICE: 0.30}
    )
    await hass.async_block_till_done()
    # valorile introduse supraviețuiesc reîncărcării declanșate de opțiuni
    assert float(_st(hass, entry, "number", "new_index").state) == 3308
    after = float(_st(hass, entry, "sensor", "cost_ex_vat").state)
    _kwh, ex, _ = reference_cost(
        3239,
        3308,
        date(2026, 10, 30),
        date(2026, 12, 3),
        10.83,
        [(date.fromisoformat(p[CONF_FROM]), p[CONF_PRICE]) for p in PRICES]
        + [(date(2026, 11, 20), 0.30)],
        21,
    )
    assert after == pytest.approx(ex, abs=0.01)
    assert after > before


async def test_two_entries_are_independent(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    other = MockConfigEntry(
        domain=DOMAIN,
        title="Garsoniera",
        data={},
        options={
            CONF_VAT: 21.0,
            CONF_PRICES: [{CONF_FROM: "2026-01-01", CONF_PRICE: 0.3}],
            CONF_WINDOW_START: 25,
            CONF_WINDOW_END: 29,
        },
    )
    await setup_entry(hass, entry)
    await setup_entry(hass, other)
    await _fill(hass, entry, 3239, 3308, "2026-10-30", "2026-12-03")
    assert _st(hass, other, "number", "new_index").state == "unknown"
    assert _st(hass, other, "sensor", "cost_inc_vat").state == "unknown"
    devices = dr.async_get(hass)
    assert devices.async_get_device(identifiers={(DOMAIN, entry.entry_id)}) is not None
    assert devices.async_get_device(identifiers={(DOMAIN, other.entry_id)}) is not None
    await _press(hass, entry)
    assert _st(hass, other, "number", "old_index").state == "unknown"


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        ("2026-12-24 23:59:30", "off"),
        ("2026-12-25 00:01:00", "on"),
        ("2026-12-29 23:59:30", "on"),
        ("2026-12-30 00:01:00", "off"),
    ],
)
async def test_reading_window_edges(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    moment: str,
    expected: str,
) -> None:
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-12-10 12:00:00+00:00")
    await setup_entry(hass, entry)
    freezer.move_to(f"{moment}+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert _st(hass, entry, "binary_sensor", "reading_window").state == expected


# ---------------------------------------------------------------------- securitate


def test_manifest_has_no_requirements_and_no_secrets() -> None:
    import json
    import pathlib

    root = (
        pathlib.Path(__file__).parent.parent / "custom_components" / "gaze_naturale_ro"
    )
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["requirements"] == []
    assert manifest["iot_class"] == "calculated"
    assert manifest["integration_type"] == "helper"
    text = "\n".join(
        p.read_text(encoding="utf-8")
        for p in root.rglob("*")
        if p.suffix in {".py", ".json", ".yaml"}
    ).lower()
    for forbidden in ("aiohttp", "requests", "httpx", "http://", "api_key", "password"):
        assert forbidden not in text, forbidden


# ------------------------------------------------ date extreme (defect corectat în 8df5d56)


def test_last_representable_date_does_not_crash() -> None:
    est = calc.estimate(
        1,
        2,
        date(9999, 12, 30),
        date(9999, 12, 31),
        10.83,
        [calc.PriceRow(date(2026, 1, 1), 0.25)],
        21,
    )
    assert est.days == 2


async def test_index_with_extra_decimals_is_rounded_to_three(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _num(hass, eid(hass, entry, "number", "new_index"), 3308.12349)
    assert float(_st(hass, entry, "number", "new_index").state) == 3308.123


async def test_missing_vat_option_defaults_to_21(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    options = {k: v for k, v in entry.options.items() if k != CONF_VAT}
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options=options)
    await setup_entry(hass, entry)
    await _fill(hass, entry, 3239, 3308, "2026-10-30", "2026-12-03")
    assert float(_st(hass, entry, "sensor", "cost_inc_vat").state) == 234.74


async def test_config_flow_vat_default_is_21(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    defaults = {
        str(k): k.default()
        for k in result["data_schema"].schema
        if k.default is not vol.UNDEFINED
    }
    assert defaults[CONF_VAT] == 21.0


def test_extreme_period_is_fast_and_consistent() -> None:
    import time

    rows = [calc.PriceRow(date(2026, 1, 1), 0.25), calc.PriceRow(date(5000, 1, 1), 0.3)]
    t0 = time.perf_counter()
    est = calc.estimate(1, 2, date(1, 1, 1), date(9999, 12, 31), 10.83, rows, 21)
    assert time.perf_counter() - t0 < 0.5
    assert est.days == date(9999, 12, 31).toordinal()
    assert sum(s.days for s in est.segments) == est.days


def test_duplicate_start_dates_use_last_row_like_before() -> None:
    rows = [
        calc.PriceRow(date(2026, 1, 1), 0.2),
        calc.PriceRow(date(2026, 1, 1), 0.4),
    ]
    segments = calc.split_by_price(date(2026, 1, 1), date(2026, 1, 3), rows)
    assert [(s.price, s.days) for s in segments] == [(0.4, 3)]
