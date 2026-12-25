"""Entități, calcul, persistență și buton."""

from __future__ import annotations

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.gaze_naturale_ro.const import (
    CONF_PRICES,
    CONF_VAT,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    DOMAIN,
)

from .conftest import eid, setup_entry


async def _set_number(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )


async def _set_date(hass: HomeAssistant, entity_id: str, value: str) -> None:
    await hass.services.async_call(
        "date", "set_value", {"entity_id": entity_id, "date": value}, blocking=True
    )


async def _fill_validation_case(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await _set_number(hass, eid(hass, entry, "number", "old_index"), 3239)
    await _set_number(hass, eid(hass, entry, "number", "new_index"), 3308)
    await _set_date(hass, eid(hass, entry, "date", "old_date"), "2026-10-30")
    await _set_date(hass, eid(hass, entry, "date", "new_date"), "2026-12-03")


def _state(hass: HomeAssistant, entry: MockConfigEntry, platform: str, key: str):
    state = hass.states.get(eid(hass, entry, platform, key))
    assert state is not None
    return state


async def test_empty_start_is_unknown(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    for key in (
        "consumption_m3",
        "consumption_kwh",
        "cost_ex_vat",
        "cost_inc_vat",
        "days",
    ):
        assert _state(hass, entry, "sensor", key).state == "unknown"
    assert _state(hass, entry, "number", "pcs").state == "10.83"
    assert _state(hass, entry, "number", "old_index").state == "unknown"


async def test_validation_case_end_to_end(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _fill_validation_case(hass, entry)
    assert float(_state(hass, entry, "sensor", "consumption_m3").state) == 69
    assert float(
        _state(hass, entry, "sensor", "consumption_kwh").state
    ) == pytest.approx(747.27)
    assert _state(hass, entry, "sensor", "days").state == "35"
    ex = _state(hass, entry, "sensor", "cost_ex_vat")
    inc = _state(hass, entry, "sensor", "cost_inc_vat")
    assert float(ex.state) == 194.00
    assert float(inc.state) == 234.74
    assert ex.attributes["estimare"] is True
    assert [p["zile"] for p in inc.attributes["perioade"]] == [2, 30, 3]
    assert (
        _state(hass, entry, "sensor", "consumption_m3").attributes[
            "unit_of_measurement"
        ]
        == "m³"
    )


async def test_negative_consumption_is_unknown(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _fill_validation_case(hass, entry)
    await _set_number(hass, eid(hass, entry, "number", "new_index"), 3000)
    for key in ("consumption_m3", "consumption_kwh", "cost_ex_vat", "cost_inc_vat"):
        assert _state(hass, entry, "sensor", key).state == "unknown"
    assert _state(hass, entry, "sensor", "days").state == "35"


async def test_new_date_before_old_date_is_unknown(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _fill_validation_case(hass, entry)
    await _set_date(hass, eid(hass, entry, "date", "new_date"), "2026-10-01")
    assert _state(hass, entry, "sensor", "days").state == "unknown"
    assert _state(hass, entry, "sensor", "cost_inc_vat").state == "unknown"
    assert _state(hass, entry, "sensor", "consumption_m3").state == "69.0"


async def test_pcs_change_updates_kwh(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _fill_validation_case(hass, entry)
    await _set_number(hass, eid(hass, entry, "number", "pcs"), 11)
    assert float(_state(hass, entry, "sensor", "consumption_kwh").state) == 759


async def test_options_change_reloads_and_recalculates(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    await _fill_validation_case(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "general"}
    )
    await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_VAT: 9.0, CONF_WINDOW_START: 25, CONF_WINDOW_END: 29},
    )
    await hass.async_block_till_done()
    inc = _state(hass, entry, "sensor", "cost_inc_vat")
    assert float(inc.state) == pytest.approx(194.00 * 1.09, abs=0.01)


async def test_close_period_button(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await setup_entry(hass, entry)
    await _fill_validation_case(hass, entry)
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": eid(hass, entry, "button", "close_period")},
        blocking=True,
    )
    assert float(_state(hass, entry, "number", "old_index").state) == 3308
    assert _state(hass, entry, "date", "old_date").state == "2026-12-03"
    # indexul nou rămâne pentru următoarea introducere
    assert float(_state(hass, entry, "number", "new_index").state) == 3308
    assert _state(hass, entry, "sensor", "consumption_m3").state == "0.0"


async def test_close_period_without_new_values_raises(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await setup_entry(hass, entry)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": eid(hass, entry, "button", "close_period")},
            blocking=True,
        )


async def test_values_persist_across_reload(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    await setup_entry(hass, entry)
    await _fill_validation_case(hass, entry)
    freezer.tick(timedelta(seconds=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert float(_state(hass, entry, "number", "new_index").state) == 3308
    assert _state(hass, entry, "date", "new_date").state == "2026-12-03"
    assert float(_state(hass, entry, "sensor", "cost_inc_vat").state) == 234.74


async def test_storage_removed_with_entry(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_storage: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    await setup_entry(hass, entry)
    await _fill_validation_case(hass, entry)
    freezer.tick(timedelta(seconds=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    key = f"{DOMAIN}.{entry.entry_id}"
    assert key in hass_storage
    assert hass_storage[key]["data"]["new_date"] == "2026-12-03"
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


@pytest.mark.parametrize(
    "stored",
    [
        "nu e dict",
        {"old_index": "abc", "new_date": "ieri", "pcs": -3},
        {"pcs": 0},
        {},
    ],
)
async def test_corrupt_storage_falls_back_to_defaults(
    hass: HomeAssistant, entry: MockConfigEntry, hass_storage: dict, stored: object
) -> None:
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": stored,
    }
    await setup_entry(hass, entry)
    assert _state(hass, entry, "number", "old_index").state == "unknown"
    assert _state(hass, entry, "date", "new_date").state == "unknown"
    assert _state(hass, entry, "number", "pcs").state == "10.83"


async def test_reading_window(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-12-10 12:00:00+00:00")
    await setup_entry(hass, entry)
    assert _state(hass, entry, "binary_sensor", "reading_window").state == "off"
    freezer.move_to("2026-12-24 23:59:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    freezer.move_to("2026-12-25 00:00:30+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert _state(hass, entry, "binary_sensor", "reading_window").state == "on"


async def test_reading_window_wraps_month_end(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-12-31 12:00:00+00:00")
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_WINDOW_START: 28, CONF_WINDOW_END: 3}
    )
    await setup_entry(hass, entry)
    assert _state(hass, entry, "binary_sensor", "reading_window").state == "on"


async def test_device_info(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await setup_entry(hass, entry)
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, entry.entry_id)})
    assert device is not None
    assert device.manufacturer == "Alexandru Viziteu"
    assert device.model == "Gaze naturale România"
    assert device.name == "Casa de test"


async def test_unload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await setup_entry(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert _state(hass, entry, "sensor", "days").state == "unavailable"


async def test_corrupt_price_rows_are_ignored(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_PRICES: [{"from": "nu-e-data", "price": 1}, {"price": 1}, "x"],
        },
    )
    await setup_entry(hass, entry)
    await _fill_validation_case(hass, entry)
    assert _state(hass, entry, "sensor", "cost_inc_vat").state == "unknown"
    assert float(_state(hass, entry, "sensor", "consumption_kwh").state) > 0


async def test_unload_flushes_pending_save(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Fără scriere forțată, o reîncărcare imediată ar pierde valorile."""
    await setup_entry(hass, entry)
    await _fill_validation_case(hass, entry)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert float(_state(hass, entry, "number", "new_index").state) == 3308
