"""Einstiegspunkt der Open-HEMS Home-Assistant-Integration."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

PANEL_URL_PATH = "open-hems"
STATIC_URL_PATH = "/open_hems_static"


async def _async_register_panel(hass: HomeAssistant) -> None:
    """Registriert das Sidebar-Panel und den statischen Frontend-Pfad einmalig."""
    from homeassistant.components import panel_custom

    from .const import DOMAIN

    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("_panel_registered"):
        return

    frontend_dir = Path(__file__).parent / "frontend"
    try:
        from homeassistant.components.http import StaticPathConfig

        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL_PATH, str(frontend_dir), cache_headers=False)]
        )
    except ImportError:
        hass.http.register_static_path(STATIC_URL_PATH, str(frontend_dir), cache_headers=False)

    await panel_custom.async_register_panel(
        hass,
        webcomponent_name="open-hems-panel",
        frontend_url_path=PANEL_URL_PATH,
        sidebar_title="Open-HEMS",
        sidebar_icon="mdi:home-lightning-bolt",
        module_url=f"{STATIC_URL_PATH}/open-hems-panel.js",
        require_admin=False,
    )
    domain_data["_panel_registered"] = True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Richtet Open-HEMS anhand eines ConfigEntry ein."""
    from .const import DOMAIN, PLATFORMS
    from .coordinator import OpenHemsCoordinator

    coordinator = OpenHemsCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await _async_register_panel(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Entlädt Open-HEMS sauber und entfernt bei Bedarf das Sidebar-Panel."""
    from homeassistant.components import frontend

    from .const import DOMAIN, PLATFORMS

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        domain_data = hass.data.get(DOMAIN, {})
        domain_data.pop(entry.entry_id, None)
        remaining_entries = [k for k in domain_data if k != "_panel_registered"]
        if not remaining_entries and domain_data.pop("_panel_registered", False):
            frontend.async_remove_panel(hass, PANEL_URL_PATH)
    return unload_ok


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Lädt die Integration bei OptionsFlow-Änderungen neu."""
    await hass.config_entries.async_reload(entry.entry_id)
