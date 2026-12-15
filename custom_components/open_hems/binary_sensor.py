"""Binärsensor für aktives § 14a-Dimmsignal (inkl. Fail-Safe-Status)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import OpenHemsCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Registriert den § 14a-Aktiv-Binärsensor."""
    coordinator: OpenHemsCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([OpenHemsP14aBinarySensor(coordinator, entry)])


class OpenHemsP14aBinarySensor(CoordinatorEntity[OpenHemsCoordinator], BinarySensorEntity):
    """Zeigt an, ob eine § 14a-Leistungsbegrenzung (regulär oder Fail-Safe) aktiv ist."""

    _attr_has_entity_name = True
    _attr_name = "§ 14a-Dimmung aktiv"
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator: OpenHemsCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_p14a_active"
        self._attr_device_info = coordinator.device_info

    @property
    def is_on(self) -> bool | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.p14a_active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self.coordinator.data is None:
            return {}
        return {
            "failsafe_triggered": self.coordinator.data.failsafe_triggered,
            "p14a_limit_w": self.coordinator.data.p14a_limit_w,
        }
