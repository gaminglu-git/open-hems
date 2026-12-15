"""Grafischer ConfigFlow und OptionsFlow für Open-HEMS (Zero-Code-Onboarding)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_EXPERIMENT_MODE,
    CONF_GRID_POWER_ENTITY,
    CONF_INVERT_GRID_POWER,
    CONF_LOAD_CONTROL_ENTITY,
    CONF_LOAD_CONTROL_TYPE,
    CONF_LOAD_MAX_POWER_W,
    CONF_MIN_RUNTIME_SEC,
    CONF_NUM_P14A_DEVICES,
    CONF_P14A_SIGNAL_ENTITY,
    CONF_PRICE_ENTITY,
    CONF_PRICE_THRESHOLD_CT,
    CONF_PROTECT_FROM_SHUTDOWN,
    CONF_PV_POWER_ENTITY,
    CONF_PV_SURPLUS_OFF_W,
    CONF_PV_SURPLUS_ON_W,
    CONF_WATCHDOG_TIMEOUT_SEC,
    DEFAULT_EXPERIMENT_MODE,
    DEFAULT_INVERT_GRID_POWER,
    DEFAULT_LOAD_MAX_POWER_W,
    DEFAULT_MIN_RUNTIME_SEC,
    DEFAULT_NUM_P14A_DEVICES,
    DEFAULT_PRICE_THRESHOLD_CT,
    DEFAULT_PROTECT_FROM_SHUTDOWN,
    DEFAULT_PV_SURPLUS_OFF_W,
    DEFAULT_PV_SURPLUS_ON_W,
    DEFAULT_WATCHDOG_TIMEOUT_SEC,
    DOMAIN,
    LOAD_TYPE_NUMBER,
    LOAD_TYPE_SWITCH,
)


class OpenHemsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Einrichtungsassistent für Open-HEMS."""

    VERSION = 1

    def __init__(self) -> None:
        self._user_data: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Schritt 1: Auswahl der vorhandenen Home-Assistant-Entitäten."""
        if user_input is not None:
            entity_id = user_input[CONF_LOAD_CONTROL_ENTITY]
            domain_prefix = entity_id.split(".", 1)[0]
            user_input[CONF_LOAD_CONTROL_TYPE] = (
                LOAD_TYPE_SWITCH if domain_prefix == LOAD_TYPE_SWITCH else LOAD_TYPE_NUMBER
            )
            self._user_data = user_input
            return await self.async_step_parameters()

        schema = vol.Schema(
            {
                vol.Required(CONF_GRID_POWER_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Required(
                    CONF_INVERT_GRID_POWER, default=DEFAULT_INVERT_GRID_POWER
                ): selector.BooleanSelector(),
                vol.Required(CONF_PV_POWER_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Required(CONF_P14A_SIGNAL_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="binary_sensor")
                ),
                vol.Required(CONF_PRICE_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Required(CONF_LOAD_CONTROL_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=["number", "switch"])
                ),
                vol.Required(
                    CONF_PROTECT_FROM_SHUTDOWN, default=DEFAULT_PROTECT_FROM_SHUTDOWN
                ): selector.BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_parameters(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Schritt 2: Anlagen- und Regelungsparameter (§ 14a, PV, Preis)."""
        if user_input is not None:
            data = {**self._user_data, **user_input}
            return self.async_create_entry(title="Open-HEMS", data=data)

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_NUM_P14A_DEVICES, default=DEFAULT_NUM_P14A_DEVICES
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=1, max=10, step=1, mode="box")
                ),
                vol.Required(
                    CONF_LOAD_MAX_POWER_W, default=DEFAULT_LOAD_MAX_POWER_W
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=500, max=22000, step=100, unit_of_measurement="W", mode="box"
                    )
                ),
                vol.Required(
                    CONF_PV_SURPLUS_ON_W, default=DEFAULT_PV_SURPLUS_ON_W
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=100, max=10000, step=50, unit_of_measurement="W", mode="box"
                    )
                ),
                vol.Required(
                    CONF_PV_SURPLUS_OFF_W, default=DEFAULT_PV_SURPLUS_OFF_W
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0, max=5000, step=50, unit_of_measurement="W", mode="box"
                    )
                ),
                vol.Required(
                    CONF_PRICE_THRESHOLD_CT, default=DEFAULT_PRICE_THRESHOLD_CT
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=-50, max=100, step=0.5, unit_of_measurement="ct/kWh", mode="box"
                    )
                ),
                vol.Required(
                    CONF_MIN_RUNTIME_SEC, default=DEFAULT_MIN_RUNTIME_SEC
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=30, max=3600, step=30, unit_of_measurement="s", mode="box"
                    )
                ),
                vol.Required(
                    CONF_WATCHDOG_TIMEOUT_SEC, default=DEFAULT_WATCHDOG_TIMEOUT_SEC
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=10, max=300, step=5, unit_of_measurement="s", mode="box"
                    )
                ),
            }
        )
        return self.async_show_form(step_id="parameters", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> OpenHemsOptionsFlowHandler:
        """Gibt den OptionsFlow für Laufzeitanpassungen zurück."""
        return OpenHemsOptionsFlowHandler(config_entry)


class OpenHemsOptionsFlowHandler(config_entries.OptionsFlow):
    """Laufzeit-Konfiguration von Schwellenwerten und Experiment-Modus."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Optionen bearbeiten."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = {**self._config_entry.data, **self._config_entry.options}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_INVERT_GRID_POWER,
                    default=current.get(CONF_INVERT_GRID_POWER, DEFAULT_INVERT_GRID_POWER),
                ): selector.BooleanSelector(),
                vol.Required(
                    CONF_PROTECT_FROM_SHUTDOWN,
                    default=current.get(CONF_PROTECT_FROM_SHUTDOWN, DEFAULT_PROTECT_FROM_SHUTDOWN),
                ): selector.BooleanSelector(),
                vol.Required(
                    CONF_PV_SURPLUS_ON_W,
                    default=current.get(CONF_PV_SURPLUS_ON_W, DEFAULT_PV_SURPLUS_ON_W),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=100, max=10000, step=50, unit_of_measurement="W", mode="box"
                    )
                ),
                vol.Required(
                    CONF_PV_SURPLUS_OFF_W,
                    default=current.get(CONF_PV_SURPLUS_OFF_W, DEFAULT_PV_SURPLUS_OFF_W),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0, max=5000, step=50, unit_of_measurement="W", mode="box"
                    )
                ),
                vol.Required(
                    CONF_PRICE_THRESHOLD_CT,
                    default=current.get(CONF_PRICE_THRESHOLD_CT, DEFAULT_PRICE_THRESHOLD_CT),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=-50, max=100, step=0.5, unit_of_measurement="ct/kWh", mode="box"
                    )
                ),
                vol.Required(
                    CONF_MIN_RUNTIME_SEC,
                    default=current.get(CONF_MIN_RUNTIME_SEC, DEFAULT_MIN_RUNTIME_SEC),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=30, max=3600, step=30, unit_of_measurement="s", mode="box"
                    )
                ),
                vol.Required(
                    CONF_EXPERIMENT_MODE,
                    default=current.get(CONF_EXPERIMENT_MODE, DEFAULT_EXPERIMENT_MODE),
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["A_UNCONTROLLED", "B_OPEN_HEMS", "C_CLOUD_HEMS"],
                        mode="dropdown",
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
