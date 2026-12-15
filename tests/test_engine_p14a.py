"""Unit-Tests für Prio 1 (§ 14a EnWG, GZF-Berechnung, Watchdog-Fail-Safe)."""

from __future__ import annotations

from datetime import timedelta

from custom_components.open_hems.const import (
    MODE_FAILSAFE_14A,
    MODE_P14A_DIMMING,
    MODE_P14A_PROTECTED,
    MODE_PV_SURPLUS,
)
from custom_components.open_hems.engine import (
    EngineConfig,
    EngineInput,
    EngineState,
    calculate_p14a_min_power_w,
    evaluate,
)


def test_gzf_calculation() -> None:
    """Prüft P_min,EMS nach BNetzA BK6-22-300."""
    assert calculate_p14a_min_power_w(1, 11000.0) == 4200.0
    assert calculate_p14a_min_power_w(2, 11000.0) == 6720.0  # 2 * 4200 * 0.80
    assert calculate_p14a_min_power_w(3, 11000.0) == 9450.0  # 3 * 4200 * 0.75
    assert calculate_p14a_min_power_w(4, 22000.0) == 11760.0  # 4 * 4200 * 0.70
    assert calculate_p14a_min_power_w(5, 22000.0) == 13650.0  # 5 * 4200 * 0.65
    # Deckelung auf Geräteleistung (z. B. 3-kW-Wärmepumpe)
    assert calculate_p14a_min_power_w(1, 3000.0) == 3000.0


def test_p14a_overrides_pv_and_min_runtime(
    base_time, default_config: EngineConfig, fresh_state: EngineState
) -> None:
    """§ 14a muss PV-Überschuss und aktive Mindestlaufzeit sofort überstimmen."""
    d1 = evaluate(
        default_config,
        EngineInput(grid_w=-6000.0, p14a_state="off", price_ct=25.0, comfort_override=False, now=base_time),
        fresh_state,
    )
    assert d1.mode == MODE_PV_SURPLUS

    # 10 Sekunden später (innerhalb min_runtime_sec=300) kommt § 14a-Signal
    t2 = base_time + timedelta(seconds=10)
    d2 = evaluate(
        default_config,
        EngineInput(grid_w=-6000.0, p14a_state="on", price_ct=25.0, comfort_override=False, now=t2),
        fresh_state,
    )
    assert d2.mode == MODE_P14A_DIMMING
    assert d2.target_w == 4200.0
    assert d2.p14a_active is True
    assert d2.failsafe_triggered is False


def test_watchdog_triggers_failsafe_after_timeout(
    base_time, default_config: EngineConfig, fresh_state: EngineState
) -> None:
    """Bei Ausfall des § 14a-Signals greift nach watchdog_timeout_sec der Fail-Safe."""
    # Gültiger Initialzustand
    evaluate(
        default_config,
        EngineInput(grid_w=500.0, p14a_state="off", price_ct=25.0, comfort_override=False, now=base_time),
        fresh_state,
    )

    # Nach 30s unavailable -> noch innerhalb des 60s-Watchdog-Fensters
    t_within = base_time + timedelta(seconds=30)
    d_within = evaluate(
        default_config,
        EngineInput(grid_w=500.0, p14a_state="unavailable", price_ct=25.0, comfort_override=False, now=t_within),
        fresh_state,
    )
    assert d_within.failsafe_triggered is False

    # Nach 61s unavailable -> Fail-Safe aktiv
    t_expired = base_time + timedelta(seconds=61)
    d_fail = evaluate(
        default_config,
        EngineInput(grid_w=500.0, p14a_state="unavailable", price_ct=25.0, comfort_override=False, now=t_expired),
        fresh_state,
    )
    assert d_fail.mode == MODE_FAILSAFE_14A
    assert d_fail.p14a_active is True
    assert d_fail.failsafe_triggered is True
    assert d_fail.target_w == 4200.0


def test_switch_load_p14a_with_protection(base_time, fresh_state: EngineState) -> None:
    """Geschützter binärer Verbraucher wird bei § 14a nicht hart abgeschaltet."""
    cfg = EngineConfig(
        load_max_power_w=11000.0,
        load_control_type="switch",
        protect_from_shutdown=True,
    )
    d = evaluate(
        cfg,
        EngineInput(grid_w=0.0, p14a_state="on", price_ct=25.0, comfort_override=False, now=base_time),
        fresh_state,
    )
    assert d.mode == MODE_P14A_PROTECTED
    assert d.switch_on is None
    assert d.p14a_active is True
