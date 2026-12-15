"""Gemeinsame Pytest-Fixtures für Open-HEMS-Unit-Tests."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from custom_components.open_hems.engine import EngineConfig, EngineState


@pytest.fixture
def base_time() -> datetime:
    """Referenz-Zeitstempel (UTC)."""
    return datetime(2026, 6, 15, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def default_config() -> EngineConfig:
    """Standardkonfiguration für eine 11-kW-Wallbox (number)."""
    return EngineConfig(
        num_p14a_devices=1,
        load_max_power_w=11000.0,
        load_control_type="number",
        protect_from_shutdown=False,
        pv_surplus_on_w=1500.0,
        pv_surplus_off_w=300.0,
        price_threshold_ct=18.0,
        price_hysteresis_ct=1.0,
        min_runtime_sec=300,
        watchdog_timeout_sec=60,
    )


@pytest.fixture
def fresh_state() -> EngineState:
    """Frischer Ausgangszustand."""
    return EngineState()
