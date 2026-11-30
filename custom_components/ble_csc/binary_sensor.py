"""Binary sensor for active pedaling state."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import CSCCoordinator
from .sensor import CSCBaseEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up CSC binary sensor entities."""
    coordinator: CSCCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CSCRidingBinarySensor(coordinator)])


class CSCRidingBinarySensor(CSCBaseEntity, BinarySensorEntity):
    """Indicates whether the bike is currently being pedaled."""

    _attr_name = "Riding"
    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:bike"

    def __init__(self, coordinator: CSCCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_riding"

    @property
    def is_on(self) -> bool:
        return (self.coordinator.data.get("cadence") or 0.0) > 0.0
