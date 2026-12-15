"""Schalter-Entität für den manuellen Komfort-Override."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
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
    """Registriert den Komfort-Override-Schalter."""
    coordinator: OpenHemsCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([OpenHemsComfortOverrideSwitch(coordinator, entry)])


class OpenHemsComfortOverrideSwitch(CoordinatorEntity[OpenHemsCoordinator], SwitchEntity):
    """Manueller Komfort-Override (übersteuert PV/Preis, aber niemals § 14a)."""

    _attr_has_entity_name = True
    _attr_name = "Komfort-Override"
    _attr_icon = "mdi:account-wrench"

    def __init__(self, coordinator: OpenHemsCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_comfort_override"
        self._attr_device_info = coordinator.device_info

    @property
    def is_on(self) -> bool:
        return self.coordinator.comfort_override

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Aktiviert den manuellen Komfort-Override."""
        self.coordinator.comfort_override = True
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Deaktiviert den manuellen Komfort-Override."""
        self.coordinator.comfort_override = False
        await self.coordinator.async_request_refresh()
