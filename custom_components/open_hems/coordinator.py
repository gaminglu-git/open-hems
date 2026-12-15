"""DataUpdateCoordinator für Open-HEMS: Einheiten-Normierung, Aktorsteuerung & Logging."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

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
    CONF_PRICE_HYSTERESIS_CT,
    CONF_PRICE_THRESHOLD_CT,
    CONF_PROTECT_FROM_SHUTDOWN,
    CONF_PV_POWER_ENTITY,
    CONF_PV_SURPLUS_OFF_W,
    CONF_PV_SURPLUS_ON_W,
    CONF_SCAN_INTERVAL_SEC,
    CONF_WATCHDOG_TIMEOUT_SEC,
    DEFAULT_EXPERIMENT_MODE,
    DEFAULT_INVERT_GRID_POWER,
    DEFAULT_LOAD_MAX_POWER_W,
    DEFAULT_MIN_RUNTIME_SEC,
    DEFAULT_NUM_P14A_DEVICES,
    DEFAULT_PRICE_HYSTERESIS_CT,
    DEFAULT_PRICE_THRESHOLD_CT,
    DEFAULT_PROTECT_FROM_SHUTDOWN,
    DEFAULT_PV_SURPLUS_OFF_W,
    DEFAULT_PV_SURPLUS_ON_W,
    DEFAULT_SCAN_INTERVAL_SEC,
    DEFAULT_WATCHDOG_TIMEOUT_SEC,
    DOMAIN,
    LOAD_TYPE_NUMBER,
    LOAD_TYPE_SWITCH,
    METRICS_LOG_FILENAME,
)
from .engine import Decision, EngineConfig, EngineInput, EngineState, evaluate
from .logger import MetricsLogger, MetricsRecord

_LOGGER = logging.getLogger(__name__)


class OpenHemsCoordinator(DataUpdateCoordinator[Decision]):
    """Koordiniert Sensor-Auslesung, Regelungs-Engine, Aktor-Befehle und Mess-Logging."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        cfg = {**entry.data, **entry.options}
        scan_sec = int(cfg.get(CONF_SCAN_INTERVAL_SEC, DEFAULT_SCAN_INTERVAL_SEC))

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_sec),
        )

        self._cfg = cfg
        self._engine_config = EngineConfig(
            num_p14a_devices=int(cfg.get(CONF_NUM_P14A_DEVICES, DEFAULT_NUM_P14A_DEVICES)),
            load_max_power_w=float(cfg.get(CONF_LOAD_MAX_POWER_W, DEFAULT_LOAD_MAX_POWER_W)),
            load_control_type=str(cfg.get(CONF_LOAD_CONTROL_TYPE, LOAD_TYPE_NUMBER)),
            protect_from_shutdown=bool(
                cfg.get(CONF_PROTECT_FROM_SHUTDOWN, DEFAULT_PROTECT_FROM_SHUTDOWN)
            ),
            pv_surplus_on_w=float(cfg.get(CONF_PV_SURPLUS_ON_W, DEFAULT_PV_SURPLUS_ON_W)),
            pv_surplus_off_w=float(cfg.get(CONF_PV_SURPLUS_OFF_W, DEFAULT_PV_SURPLUS_OFF_W)),
            price_threshold_ct=float(cfg.get(CONF_PRICE_THRESHOLD_CT, DEFAULT_PRICE_THRESHOLD_CT)),
            price_hysteresis_ct=float(
                cfg.get(CONF_PRICE_HYSTERESIS_CT, DEFAULT_PRICE_HYSTERESIS_CT)
            ),
            min_runtime_sec=int(cfg.get(CONF_MIN_RUNTIME_SEC, DEFAULT_MIN_RUNTIME_SEC)),
            watchdog_timeout_sec=int(
                cfg.get(CONF_WATCHDOG_TIMEOUT_SEC, DEFAULT_WATCHDOG_TIMEOUT_SEC)
            ),
        )
        self._engine_state = EngineState()
        self.comfort_override: bool = False
        self._last_sent_target_w: float | None = None
        self._last_sent_switch_on: bool | None = None
        self._prev_p14a_active: bool = False

        log_path = Path(hass.config.path(METRICS_LOG_FILENAME))
        self._metrics_logger = MetricsLogger(log_path)

    @property
    def device_info(self) -> DeviceInfo:
        """Gemeinsame Geräteinformation für die HA-Geräteübersicht."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.entry.entry_id)},
            name="Open-HEMS",
            manufacturer="Open-HEMS",
            model="§ 14a / PV / Preis HEMS",
            entry_type=DeviceEntryType.SERVICE,
        )

    def _read_power_w(self, entity_id: str, invert: bool = False) -> float:
        """Liest eine Leistungs-Entität und normiert kW automatisch auf W."""
        state = self.hass.states.get(entity_id)
        if state is None or state.state in ("unknown", "unavailable", ""):
            return 0.0
        try:
            value = float(state.state)
        except ValueError:
            return 0.0

        unit = str(state.attributes.get("unit_of_measurement", "W")).strip().lower()
        if unit == "kw":
            value *= 1000.0
        return -value if invert else value

    def _read_price_ct(self, entity_id: str) -> float | None:
        """Liest den Strompreis und normiert EUR/kWh automatisch auf ct/kWh."""
        state = self.hass.states.get(entity_id)
        if state is None or state.state in ("unknown", "unavailable", ""):
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None

        unit = str(state.attributes.get("unit_of_measurement", "ct/kWh")).strip().lower()
        if unit in ("eur/kwh", "€/kwh"):
            value *= 100.0
        return value

    def _read_p14a_state(self, entity_id: str) -> str | None:
        state = self.hass.states.get(entity_id)
        if state is None:
            return None
        return state.state

    async def _async_apply_decision(self, decision: Decision) -> float | None:
        """Sendet den berechneten Sollwert bzw. Schaltbefehl an die Ziel-Entität."""
        target_entity = str(self._cfg[CONF_LOAD_CONTROL_ENTITY])
        t_start = time.perf_counter()
        command_sent = False

        if self._engine_config.load_control_type == LOAD_TYPE_NUMBER:
            if self._last_sent_target_w != decision.target_w:
                await self.hass.services.async_call(
                    "number",
                    "set_value",
                    {"entity_id": target_entity, "value": decision.target_w},
                    blocking=True,
                )
                self._last_sent_target_w = decision.target_w
                command_sent = True
        elif self._engine_config.load_control_type == LOAD_TYPE_SWITCH:
            if (
                decision.switch_on is not None
                and self._last_sent_switch_on != decision.switch_on
            ):
                service = "turn_on" if decision.switch_on else "turn_off"
                await self.hass.services.async_call(
                    "switch",
                    service,
                    {"entity_id": target_entity},
                    blocking=True,
                )
                self._last_sent_switch_on = decision.switch_on
                command_sent = True

        if command_sent:
            return round((time.perf_counter() - t_start) * 1000.0, 2)
        return None

    async def _async_update_data(self) -> Decision:
        """Zyklische Aktualisierung: Lesen -> Engine -> Aktor -> JSONL-Log."""
        now = datetime.now(timezone.utc)
        invert_grid = bool(self._cfg.get(CONF_INVERT_GRID_POWER, DEFAULT_INVERT_GRID_POWER))

        grid_w = self._read_power_w(str(self._cfg[CONF_GRID_POWER_ENTITY]), invert=invert_grid)
        pv_w = self._read_power_w(str(self._cfg[CONF_PV_POWER_ENTITY]), invert=False)
        p14a_state = self._read_p14a_state(str(self._cfg[CONF_P14A_SIGNAL_ENTITY]))
        price_ct = self._read_price_ct(str(self._cfg[CONF_PRICE_ENTITY]))

        inp = EngineInput(
            grid_w=grid_w,
            p14a_state=p14a_state,
            price_ct=price_ct,
            comfort_override=self.comfort_override,
            now=now,
        )
        decision = evaluate(self._engine_config, inp, self._engine_state)
        latency_ms = await self._async_apply_decision(decision)

        record = MetricsRecord(
            timestamp_iso=now.isoformat(),
            experiment_mode=str(self._cfg.get(CONF_EXPERIMENT_MODE, DEFAULT_EXPERIMENT_MODE)),
            grid_w=round(grid_w, 1),
            pv_w=round(pv_w, 1),
            price_ct=round(price_ct, 2) if price_ct is not None else None,
            p14a_input=p14a_state,
            decision_mode=decision.mode,
            target_w=decision.target_w,
            p14a_active=decision.p14a_active,
            failsafe_triggered=decision.failsafe_triggered,
            action_latency_ms=latency_ms,
        )
        await self.hass.async_add_executor_job(self._metrics_logger.append, record)
        self._prev_p14a_active = decision.p14a_active
        return decision
