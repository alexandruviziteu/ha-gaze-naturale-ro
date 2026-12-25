"""„Autocitire deschisă”: pornit în zilele din lună setate în opțiuni."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from . import GazConfigEntry
from .calc import window_open
from .coordinator import GazCoordinator
from .entity import GazEntity
from .options import window

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GazConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([GazReadingWindow(entry.runtime_data)])


class GazReadingWindow(GazEntity, BinarySensorEntity):
    def __init__(self, coordinator: GazCoordinator) -> None:
        super().__init__(coordinator, "reading_window")

    @property
    def is_on(self) -> bool:
        start, end = window(self.coordinator.config_entry.options)
        return window_open(dt_util.now().day, start, end)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        @callback
        def _midnight(_now: datetime) -> None:
            self.async_write_ha_state()

        self.async_on_remove(
            async_track_time_change(self.hass, _midnight, hour=0, minute=0, second=5)
        )
