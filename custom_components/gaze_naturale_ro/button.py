"""Butonul „Închide perioada”."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import GazConfigEntry
from .const import DOMAIN
from .coordinator import GazCoordinator
from .entity import GazEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GazConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([GazClosePeriodButton(entry.runtime_data)])


class GazClosePeriodButton(GazEntity, ButtonEntity):
    """Mută indexul și data noi în cele vechi, pentru perioada următoare."""

    def __init__(self, coordinator: GazCoordinator) -> None:
        super().__init__(coordinator, "close_period")

    async def async_press(self) -> None:
        state = self.coordinator.data
        if state.new_index is None or state.new_date is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="nothing_to_close"
            )
        self.coordinator.update_values(
            old_index=state.new_index, old_date=state.new_date
        )
