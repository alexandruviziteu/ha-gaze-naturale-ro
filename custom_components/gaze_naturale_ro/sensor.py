"""Senzori calculați: consum, cost estimat, preț mediu, zile."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import UnitOfEnergy, UnitOfTime, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import GazConfigEntry
from .calc import Estimate
from .coordinator import GazCoordinator
from .entity import GazEntity

PARALLEL_UPDATES = 0

CURRENCY = "RON"


@dataclass(frozen=True, kw_only=True)
class GazSensorDescription(SensorEntityDescription):
    value_fn: Callable[[Estimate], float | int | None]
    is_estimate: bool = False


DESCRIPTIONS = (
    GazSensorDescription(
        key="consumption_m3",
        value_fn=lambda e: e.consumption_m3,
        device_class=SensorDeviceClass.GAS,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        suggested_display_precision=3,
    ),
    GazSensorDescription(
        key="consumption_kwh",
        value_fn=lambda e: e.consumption_kwh,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
    ),
    GazSensorDescription(
        key="cost_ex_vat",
        value_fn=lambda e: e.cost_ex_vat,
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=CURRENCY,
        suggested_display_precision=2,
        is_estimate=True,
    ),
    GazSensorDescription(
        key="cost_inc_vat",
        value_fn=lambda e: e.cost_inc_vat,
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=CURRENCY,
        suggested_display_precision=2,
        is_estimate=True,
    ),
    GazSensorDescription(
        key="avg_price",
        value_fn=lambda e: e.avg_price,
        native_unit_of_measurement=f"{CURRENCY}/kWh",
        suggested_display_precision=5,
        is_estimate=True,
    ),
    GazSensorDescription(
        key="days",
        value_fn=lambda e: e.days,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.DAYS,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GazConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(GazSensor(coordinator, d) for d in DESCRIPTIONS)


class GazSensor(GazEntity, SensorEntity):
    entity_description: GazSensorDescription

    def __init__(
        self, coordinator: GazCoordinator, description: GazSensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | int | None:
        return self.entity_description.value_fn(self.coordinator.estimate)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.entity_description.is_estimate:
            return None
        attrs: dict[str, Any] = {"estimare": True}
        segments = self.coordinator.estimate.segments
        if segments:
            attrs["perioade"] = [
                {"de_la": s.start.isoformat(), "pret": s.price, "zile": s.days}
                for s in segments
            ]
        return attrs
