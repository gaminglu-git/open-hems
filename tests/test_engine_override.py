"""Unit-Tests für manuellen Komfort-Override und Abschaltschutz."""

from __future__ import annotations

from custom_components.open_hems.const import (
    MODE_COMFORT_OVERRIDE,
    MODE_P14A_DIMMING,
    MODE_STANDBY,
)
from custom_components.open_hems.engine import EngineConfig, EngineInput, EngineState, evaluate


def test_comfort_override_active_in_normal_mode(
    base_time, default_config: EngineConfig, fresh_state: EngineState
) -> None:
    """Komfort-Override erzwingt Nennleistung im Normalbetrieb."""
    d = evaluate(
        default_config,
        EngineInput(grid_w=1000.0, p14a_state="off", price_ct=30.0, comfort_override=True, now=base_time),
        fresh_state,
    )
    assert d.mode == MODE_COMFORT_OVERRIDE
    assert d.target_w == 11000.0
    assert d.p14a_active is False


def test_p14a_always_beats_comfort_override(
    base_time, default_config: EngineConfig, fresh_state: EngineState
) -> None:
    """§ 14a hat auch bei aktivem Komfort-Override zwingend Vorrang."""
    d = evaluate(
        default_config,
        EngineInput(grid_w=1000.0, p14a_state="on", price_ct=30.0, comfort_override=True, now=base_time),
        fresh_state,
    )
    assert d.mode == MODE_P14A_DIMMING
    assert d.target_w == 4200.0
    assert d.p14a_active is True


def test_protected_switch_never_turns_off_in_standby(base_time, fresh_state: EngineState) -> None:
    """Geschützter Switch-Verbraucher erhält im Standby kein turn_off."""
    cfg = EngineConfig(
        load_max_power_w=3000.0,
        load_control_type="switch",
        protect_from_shutdown=True,
    )
    d = evaluate(
        cfg,
        EngineInput(grid_w=800.0, p14a_state="off", price_ct=30.0, comfort_override=False, now=base_time),
        fresh_state,
    )
    assert d.mode == MODE_STANDBY
    assert d.switch_on is None
