"""Unit-Tests für Prio 2 (PV-Überschuss), Prio 3 (Preis) & Anti-Takten."""

from __future__ import annotations

from datetime import timedelta

from custom_components.open_hems.const import (
    MODE_DYNAMIC_PRICE,
    MODE_PV_SURPLUS,
    MODE_STANDBY,
)
from custom_components.open_hems.engine import EngineConfig, EngineInput, EngineState, evaluate


def test_pv_surplus_hysteresis_and_min_runtime(
    base_time, default_config: EngineConfig, fresh_state: EngineState
) -> None:
    """Prüft Einschalt-/Ausschaltschwelle und Mindestlaufzeit gegen Regelschwingungen."""
    # Unter Einschaltschwelle (1500 W) -> Standby
    d0 = evaluate(
        default_config,
        EngineInput(grid_w=-1000.0, p14a_state="off", price_ct=25.0, comfort_override=False, now=base_time),
        fresh_state,
    )
    assert d0.mode == MODE_STANDBY

    # 2000 W Überschuss -> PV_SURPLUS startet
    t1 = base_time + timedelta(seconds=10)
    d1 = evaluate(
        default_config,
        EngineInput(grid_w=-2000.0, p14a_state="off", price_ct=25.0, comfort_override=False, now=t1),
        fresh_state,
    )
    assert d1.mode == MODE_PV_SURPLUS
    assert d1.target_w == 2000.0

    # 60s später bricht PV ein (Netzbezug 3000 W) -> Mindestlaufzeit (300s) hält PV_SURPLUS
    t2 = t1 + timedelta(seconds=60)
    d2 = evaluate(
        default_config,
        EngineInput(grid_w=3000.0, p14a_state="off", price_ct=25.0, comfort_override=False, now=t2),
        fresh_state,
    )
    assert d2.mode == MODE_PV_SURPLUS

    # Nach Ablauf der Mindestlaufzeit (301s) fällt Überschuss unter 300 W -> Standby
    t3 = t1 + timedelta(seconds=301)
    d3 = evaluate(
        default_config,
        EngineInput(grid_w=3000.0, p14a_state="off", price_ct=25.0, comfort_override=False, now=t3),
        fresh_state,
    )
    assert d3.mode == MODE_STANDBY
    assert d3.target_w == 0.0


def test_dynamic_price_priority_and_hysteresis(
    base_time, default_config: EngineConfig, fresh_state: EngineState
) -> None:
    """Preisgeführtes Laden greift bei Preis <= Schwelle und nutzt +1 ct Hysterese."""
    d1 = evaluate(
        default_config,
        EngineInput(grid_w=500.0, p14a_state="off", price_ct=17.5, comfort_override=False, now=base_time),
        fresh_state,
    )
    assert d1.mode == MODE_DYNAMIC_PRICE
    assert d1.target_w == 11000.0

    # Nach Mindestlaufzeit steigt Preis auf 18.8 ct (noch <= 18.0 + 1.0 Hysterese) -> bleibt aktiv
    t2 = base_time + timedelta(seconds=310)
    d2 = evaluate(
        default_config,
        EngineInput(grid_w=500.0, p14a_state="off", price_ct=18.8, comfort_override=False, now=t2),
        fresh_state,
    )
    assert d2.mode == MODE_DYNAMIC_PRICE

    # Preis steigt über 19.0 ct -> Standby
    t3 = t2 + timedelta(seconds=10)
    d3 = evaluate(
        default_config,
        EngineInput(grid_w=500.0, p14a_state="off", price_ct=19.5, comfort_override=False, now=t3),
        fresh_state,
    )
    assert d3.mode == MODE_STANDBY
