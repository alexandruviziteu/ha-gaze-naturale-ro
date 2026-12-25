"""Datele celor două indexuri."""

from __future__ import annotations

import datetime as dt

from homeassistant.components.date import DateEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import GazConfigEntry
from .coordinator import GazCoordinator
from .entity import GazEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GazConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [GazDate(coordinator, "old_date"), GazDate(coordinator, "new_date")]
    )


class GazDate(GazEntity, DateEntity):
    def __init__(self, coordinator: GazCoordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._field = key

    @property
    def native_value(self) -> dt.date | None:
        value: dt.date | None = getattr(self.coordinator.data, self._field)
        return value

    async def async_set_value(self, value: dt.date) -> None:
        self.coordinator.update_values(**{self._field: value})
