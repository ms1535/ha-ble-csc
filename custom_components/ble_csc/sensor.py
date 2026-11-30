"""Sensor entities for BLE Cycling Cadence (CSC)."""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CSCCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up CSC sensor entities."""
    coordinator: CSCCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            CSCCadenceSensor(coordinator),
            CSCCrankRevolutionsSensor(coordinator),
            CSCBatterySensor(coordinator),
        ]
    )


class CSCBaseEntity(CoordinatorEntity[CSCCoordinator]):
    """Base entity for BLE CSC."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CSCCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.address)},
            name=coordinator.device_name,
            manufacturer="BLE CSC",
            model="Cycling Cadence Sensor",
        )


class CSCCadenceSensor(CSCBaseEntity, SensorEntity):
    """Live pedaling cadence in RPM."""

    _attr_name = "Cadence"
    _attr_native_unit_of_measurement = "RPM"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:bike-fast"

    def __init__(self, coordinator: CSCCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_cadence"

    @property
    def native_value(self) -> float:
        return self.coordinator.data.get("cadence", 0.0)


class CSCCrankRevolutionsSensor(CSCBaseEntity, SensorEntity):
    """Cumulative crank revolutions reported by the sensor."""

    _attr_name = "Crank Revolutions"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_icon = "mdi:rotate-right"

    def __init__(self, coordinator: CSCCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_crank_revolutions"

    @property
    def native_value(self) -> int:
        return self.coordinator.data.get("crank_revolutions", 0)


class CSCBatterySensor(CSCBaseEntity, SensorEntity):
    """Battery percentage reported by the sensor."""

    _attr_name = "Battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: CSCCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_battery"

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.get("battery")
