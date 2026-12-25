"""Fixturi comune; toate valorile sunt fictive."""

from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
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

PRICES = [
    {CONF_FROM: "2026-10-30", CONF_PRICE: 0.25112},
    {CONF_FROM: "2026-11-01", CONF_PRICE: 0.26214},
    {CONF_FROM: "2026-12-01", CONF_PRICE: 0.23997},
]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    return None


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Casa de test",
        data={},
        options={
            CONF_VAT: 21.0,
            CONF_PRICES: [dict(p) for p in PRICES],
            CONF_WINDOW_START: 25,
            CONF_WINDOW_END: 29,
        },
    )


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def eid(hass: HomeAssistant, entry: MockConfigEntry, platform: str, key: str) -> str:
    found = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry.entry_id}_{key}"
    )
    assert found is not None, f"{platform}.{key} lipsește"
    return found
