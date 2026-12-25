"""Valori introduse de utilizator: indexuri (m³) și puterea calorifică."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import GazConfigEntry
from .coordinator import GazCoordinator, GazState
from .entity import GazEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class GazNumberDescription(NumberEntityDescription):
    value_fn: Callable[[GazState], float | None]
    field: str


DESCRIPTIONS = (
    GazNumberDescription(
        key="old_index",
        field="old_index",
        value_fn=lambda s: s.old_index,
        device_class=NumberDeviceClass.GAS,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        native_min_value=0,
        native_max_value=99_999_999,
        native_step=0.001,
        mode=NumberMode.BOX,
    ),
    GazNumberDescription(
        key="new_index",
        field="new_index",
        value_fn=lambda s: s.new_index,
        device_class=NumberDeviceClass.GAS,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        native_min_value=0,
        native_max_value=99_999_999,
        native_step=0.001,
        mode=NumberMode.BOX,
    ),
    GazNumberDescription(
        key="pcs",
        field="pcs",
        value_fn=lambda s: s.pcs,
        native_unit_of_measurement="kWh/m³",
        native_min_value=1,
        native_max_value=20,
        native_step=0.001,
        mode=NumberMode.BOX,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GazConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(GazNumber(coordinator, d) for d in DESCRIPTIONS)


class GazNumber(GazEntity, NumberEntity):
    entity_description: GazNumberDescription

    def __init__(
        self, coordinator: GazCoordinator, description: GazNumberDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        return self.entity_description.value_fn(self.coordinator.data)

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.update_values(
            **{self.entity_description.field: round(value, 3)}
        )
