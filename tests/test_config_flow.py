"""Config flow și options flow."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gaze_naturale_ro.const import (
    CONF_FROM,
    CONF_PRICE,
    CONF_PRICES,
    CONF_VAT,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    DOMAIN,
)

from .conftest import setup_entry


async def _create(
    hass: HomeAssistant, name: str = "Casa"
) -> config_entries.ConfigEntry:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": name, "price": 0.25, "vat": 21}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    return result["result"]


async def test_user_flow_creates_entry_with_first_price(hass: HomeAssistant) -> None:
    entry = await _create(hass, "  Casa  ")
    assert entry.title == "Casa"
    assert entry.data == {}
    assert entry.options[CONF_VAT] == 21.0
    assert len(entry.options[CONF_PRICES]) == 1
    assert entry.options[CONF_PRICES][0][CONF_PRICE] == 0.25
    assert (entry.options[CONF_WINDOW_START], entry.options[CONF_WINDOW_END]) == (
        25,
        29,
    )


async def test_blank_name_falls_back(hass: HomeAssistant) -> None:
    assert (await _create(hass, "   ")).title == "Gaze naturale"


async def test_multiple_entries_allowed(hass: HomeAssistant) -> None:
    a = await _create(hass, "A")
    b = await _create(hass, "B")
    assert a.entry_id != b.entry_id
    assert len(hass.config_entries.async_entries(DOMAIN)) == 2


async def _options(hass: HomeAssistant, entry: MockConfigEntry, step: str, data: dict):
    await setup_entry(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step}
    )
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.options.async_configure(result["flow_id"], data)


async def test_options_general(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    result = await _options(
        hass, entry, "general", {CONF_VAT: 9, CONF_WINDOW_START: 28, CONF_WINDOW_END: 3}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_VAT] == 9.0
    assert (entry.options[CONF_WINDOW_START], entry.options[CONF_WINDOW_END]) == (28, 3)
    assert len(entry.options[CONF_PRICES]) == 3  # restul opțiunilor rămâne


async def test_options_add_price_sorted(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    result = await _options(
        hass, entry, "add_price", {CONF_FROM: "2026-11-15", CONF_PRICE: 0.3}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert [r[CONF_FROM] for r in entry.options[CONF_PRICES]] == [
        "2026-10-30",
        "2026-11-01",
        "2026-11-15",
        "2026-12-01",
    ]


async def test_options_add_price_same_date_replaces(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await _options(hass, entry, "add_price", {CONF_FROM: "2026-11-01", CONF_PRICE: 0.9})
    rows = entry.options[CONF_PRICES]
    assert len(rows) == 3
    assert [r[CONF_PRICE] for r in rows if r[CONF_FROM] == "2026-11-01"] == [0.9]


async def test_options_remove_price(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    result = await _options(hass, entry, "remove_price", {CONF_PRICES: ["2026-11-01"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert [r[CONF_FROM] for r in entry.options[CONF_PRICES]] == [
        "2026-10-30",
        "2026-12-01",
    ]


async def test_options_cannot_remove_last_price(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    result = await _options(
        hass,
        entry,
        "remove_price",
        {CONF_PRICES: ["2026-10-30", "2026-11-01", "2026-12-01"]},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "last_price"}
    assert len(entry.options[CONF_PRICES]) == 3
