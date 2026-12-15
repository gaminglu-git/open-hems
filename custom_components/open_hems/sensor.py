"""Ausgangs-Sensoren für Open-HEMS (Klartext-Status & Leistungssollwert)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfPower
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
    """Registriert die Open-HEMS-Sensoren."""
    coordinator: OpenHemsCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            OpenHemsStatusSensor(coordinator, entry),
            OpenHemsTargetPowerSensor(coordinator, entry),
        ]
    )


class OpenHemsStatusSensor(CoordinatorEntity[OpenHemsCoordinator], SensorEntity):
    """Klartext-Status der aktuellen Regelentscheidung."""

    _attr_has_entity_name = True
    _attr_name = "Regelungsstatus"
    _attr_icon = "mdi:home-lightning-bolt"

    def __init__(self, coordinator: OpenHemsCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_status"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self) -> str | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.status_label

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self.coordinator.data is None:
            return {}
        return {
            "mode_code": self.coordinator.data.mode,
            "p14a_limit_w": self.coordinator.data.p14a_limit_w,
            "failsafe_triggered": self.coordinator.data.failsafe_triggered,
        }


class OpenHemsTargetPowerSensor(CoordinatorEntity[OpenHemsCoordinator], SensorEntity):
    """Berechneter Leistungssollwert in Watt."""

    _attr_has_entity_name = True
    _attr_name = "Berechneter Leistungssollwert"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: OpenHemsCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_target_power"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.target_w
