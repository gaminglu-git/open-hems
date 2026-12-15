"""Konstanten und Standardwerte für die Open-HEMS-Integration."""

from __future__ import annotations

DOMAIN = "open_hems"
PLATFORMS: list[str] = ["sensor", "binary_sensor", "switch"]

# Logdatei im Home-Assistant-Konfigurationsverzeichnis
METRICS_LOG_FILENAME = "open_hems_metrics.jsonl"

# Konfigurationsschlüssel (ConfigEntry.data & ConfigEntry.options)
CONF_GRID_POWER_ENTITY = "grid_power_entity"
CONF_PV_POWER_ENTITY = "pv_power_entity"
CONF_P14A_SIGNAL_ENTITY = "p14a_signal_entity"
CONF_PRICE_ENTITY = "price_entity"
CONF_LOAD_CONTROL_ENTITY = "load_control_entity"
CONF_LOAD_CONTROL_TYPE = "load_control_type"
CONF_INVERT_GRID_POWER = "invert_grid_power"
CONF_PROTECT_FROM_SHUTDOWN = "protect_from_shutdown"

CONF_NUM_P14A_DEVICES = "num_p14a_devices"
CONF_LOAD_MAX_POWER_W = "load_max_power_w"
CONF_PV_SURPLUS_ON_W = "pv_surplus_on_w"
CONF_PV_SURPLUS_OFF_W = "pv_surplus_off_w"
CONF_PRICE_THRESHOLD_CT = "price_threshold_ct"
CONF_PRICE_HYSTERESIS_CT = "price_hysteresis_ct"
CONF_MIN_RUNTIME_SEC = "min_runtime_sec"
CONF_WATCHDOG_TIMEOUT_SEC = "watchdog_timeout_sec"
CONF_SCAN_INTERVAL_SEC = "scan_interval_sec"
CONF_EXPERIMENT_MODE = "experiment_mode"

# Standardwerte
DEFAULT_INVERT_GRID_POWER = False
DEFAULT_PROTECT_FROM_SHUTDOWN = False
DEFAULT_NUM_P14A_DEVICES = 1
DEFAULT_LOAD_MAX_POWER_W = 11000.0
DEFAULT_PV_SURPLUS_ON_W = 1500.0
DEFAULT_PV_SURPLUS_OFF_W = 300.0
DEFAULT_PRICE_THRESHOLD_CT = 18.0
DEFAULT_PRICE_HYSTERESIS_CT = 1.0
DEFAULT_MIN_RUNTIME_SEC = 300
DEFAULT_WATCHDOG_TIMEOUT_SEC = 60
DEFAULT_SCAN_INTERVAL_SEC = 10
DEFAULT_EXPERIMENT_MODE = "B_OPEN_HEMS"

# § 14a EnWG / BNetzA BK6-22-300 Konstanten
P14A_MIN_POWER_PER_DEVICE_W = 4200.0
GZF_TABLE: dict[int, float] = {
    1: 1.00,
    2: 0.80,
    3: 0.75,
    4: 0.70,
}
GZF_DEFAULT_5_PLUS = 0.65

# Regelungs-Modi (Zustände)
MODE_P14A_DIMMING = "P14A_DIMMING"
MODE_P14A_PROTECTED = "P14A_PROTECTED"
MODE_FAILSAFE_14A = "FAILSAFE_14A"
MODE_COMFORT_OVERRIDE = "COMFORT_OVERRIDE"
MODE_PV_SURPLUS = "PV_SURPLUS"
MODE_DYNAMIC_PRICE = "DYNAMIC_PRICE"
MODE_STANDBY = "STANDBY"

# Klartext-Anzeigen für Status-Sensor
MODE_LABELS_DE: dict[str, str] = {
    MODE_P14A_DIMMING: "§ 14a-Dimmung aktiv",
    MODE_P14A_PROTECTED: "§ 14a-Schutz aktiv (Verbraucher geschützt)",
    MODE_FAILSAFE_14A: "Fail-Safe (§ 14a-Fallback)",
    MODE_COMFORT_OVERRIDE: "Komfort-Override (Normalbetrieb)",
    MODE_PV_SURPLUS: "PV-Überschussladen",
    MODE_DYNAMIC_PRICE: "Preisgeführtes Laden",
    MODE_STANDBY: "Standby",
}

# Steuerungstypen
LOAD_TYPE_NUMBER = "number"
LOAD_TYPE_SWITCH = "switch"
