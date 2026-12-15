"""Reine, HA-unabhängige Regelungs-Engine (3-Stufen-Heuristik + § 14a-Schutzlogik)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from .const import (
    GZF_DEFAULT_5_PLUS,
    GZF_TABLE,
    LOAD_TYPE_SWITCH,
    MODE_COMFORT_OVERRIDE,
    MODE_DYNAMIC_PRICE,
    MODE_FAILSAFE_14A,
    MODE_LABELS_DE,
    MODE_P14A_DIMMING,
    MODE_P14A_PROTECTED,
    MODE_PV_SURPLUS,
    MODE_STANDBY,
    P14A_MIN_POWER_PER_DEVICE_W,
)


def calculate_p14a_min_power_w(num_devices: int, load_max_power_w: float) -> float:
    """Berechnet P_min,EMS nach § 14a EnWG (BK6-22-300) unter Berücksichtigung des GZF."""
    n = max(1, num_devices)
    if n == 1:
        raw_limit = P14A_MIN_POWER_PER_DEVICE_W
    else:
        gzf = GZF_TABLE.get(n, GZF_DEFAULT_5_PLUS)
        raw_limit = max(P14A_MIN_POWER_PER_DEVICE_W, n * P14A_MIN_POWER_PER_DEVICE_W * gzf)
    return min(raw_limit, max(0.0, load_max_power_w))


def _clamp(value: float, min_val: float, max_val: float) -> float:
    return max(min_val, min(value, max_val))


@dataclass(frozen=True)
class EngineConfig:
    """Statische und per OptionsFlow anpassbare Parameter der Regelungs-Engine."""

    num_p14a_devices: int = 1
    load_max_power_w: float = 11000.0
    load_control_type: str = "number"
    protect_from_shutdown: bool = False
    pv_surplus_on_w: float = 1500.0
    pv_surplus_off_w: float = 300.0
    price_threshold_ct: float = 18.0
    price_hysteresis_ct: float = 1.0
    min_runtime_sec: int = 300
    watchdog_timeout_sec: int = 60


@dataclass(frozen=True)
class EngineInput:
    """Normalisierte Eingangsdaten für einen Regelungszyklus."""

    grid_w: float
    p14a_state: str | None
    price_ct: float | None
    comfort_override: bool
    now: datetime


@dataclass
class EngineState:
    """Persistenter Zustand zwischen den Regelungszyklen."""

    active_mode: str = MODE_STANDBY
    current_target_w: float = 0.0
    mode_entered_ts: datetime | None = None
    last_valid_p14a_ts: datetime | None = None


@dataclass(frozen=True)
class Decision:
    """Ergebnis eines Regelungszyklus."""

    mode: str
    status_label: str
    target_w: float
    switch_on: bool | None
    p14a_active: bool
    failsafe_triggered: bool
    p14a_limit_w: float


def _build_decision(
    mode: str,
    target_w: float,
    switch_on: bool | None,
    p14a_active: bool,
    failsafe_triggered: bool,
    p14a_limit_w: float,
    state: EngineState,
    now: datetime,
) -> Decision:
    if state.active_mode != mode or state.mode_entered_ts is None:
        state.active_mode = mode
        state.mode_entered_ts = now
    state.current_target_w = target_w
    return Decision(
        mode=mode,
        status_label=MODE_LABELS_DE.get(mode, mode),
        target_w=round(target_w, 1),
        switch_on=switch_on,
        p14a_active=p14a_active,
        failsafe_triggered=failsafe_triggered,
        p14a_limit_w=round(p14a_limit_w, 1),
    )


def _apply_p14a_rule(
    config: EngineConfig,
    state: EngineState,
    now: datetime,
    p_min_ems: float,
    failsafe: bool,
) -> Decision:
    base_mode = MODE_FAILSAFE_14A if failsafe else MODE_P14A_DIMMING

    if config.load_control_type == LOAD_TYPE_SWITCH:
        if config.load_max_power_w <= p_min_ems:
            # Verbraucher unterschreitet zulässiges § 14a-Limit -> darf eingeschaltet bleiben
            return _build_decision(
                mode=base_mode,
                target_w=config.load_max_power_w,
                switch_on=None,
                p14a_active=True,
                failsafe_triggered=failsafe,
                p14a_limit_w=p_min_ems,
                state=state,
                now=now,
            )
        if config.protect_from_shutdown:
            return _build_decision(
                mode=MODE_P14A_PROTECTED,
                target_w=config.load_max_power_w,
                switch_on=None,
                p14a_active=True,
                failsafe_triggered=failsafe,
                p14a_limit_w=p_min_ems,
                state=state,
                now=now,
            )
        return _build_decision(
            mode=base_mode,
            target_w=0.0,
            switch_on=False,
            p14a_active=True,
            failsafe_triggered=failsafe,
            p14a_limit_w=p_min_ems,
            state=state,
            now=now,
        )

    return _build_decision(
        mode=base_mode,
        target_w=p_min_ems,
        switch_on=None,
        p14a_active=True,
        failsafe_triggered=failsafe,
        p14a_limit_w=p_min_ems,
        state=state,
        now=now,
    )


def evaluate(config: EngineConfig, inp: EngineInput, state: EngineState) -> Decision:
    """Führt einen deterministischen Regelungszyklus aus und aktualisiert `state`."""
    p_min_ems = calculate_p14a_min_power_w(config.num_p14a_devices, config.load_max_power_w)
    watchdog_delta = timedelta(seconds=config.watchdog_timeout_sec)

    # 1. Prio 1: § 14a EnWG & Watchdog-Fail-Safe (unbedingter Vorrang)
    if inp.p14a_state in ("unavailable", "unknown", None):
        if state.last_valid_p14a_ts is None or (inp.now - state.last_valid_p14a_ts) > watchdog_delta:
            return _apply_p14a_rule(config, state, inp.now, p_min_ems, failsafe=True)
        # Noch innerhalb des Watchdog-Fensters: falls zuvor P14A aktiv war, sicherheitshalber halten
        if state.active_mode in (MODE_P14A_DIMMING, MODE_P14A_PROTECTED, MODE_FAILSAFE_14A):
            return _apply_p14a_rule(config, state, inp.now, p_min_ems, failsafe=False)
    else:
        state.last_valid_p14a_ts = inp.now
        if inp.p14a_state == "on":
            return _apply_p14a_rule(config, state, inp.now, p_min_ems, failsafe=False)

    # 2. Manueller Komfort-Override (nur aktiv, wenn kein § 14a greift)
    if inp.comfort_override:
        switch_cmd = True if config.load_control_type == LOAD_TYPE_SWITCH else None
        return _build_decision(
            mode=MODE_COMFORT_OVERRIDE,
            target_w=config.load_max_power_w,
            switch_on=switch_cmd,
            p14a_active=False,
            failsafe_triggered=False,
            p14a_limit_w=p_min_ems,
            state=state,
            now=inp.now,
        )

    # 3. Mindestlaufzeit-Schutz (Anti-Takten für Prio 2 & 3)
    min_runtime = timedelta(seconds=config.min_runtime_sec)
    if (
        state.active_mode in (MODE_PV_SURPLUS, MODE_DYNAMIC_PRICE)
        and state.mode_entered_ts is not None
        and (inp.now - state.mode_entered_ts) < min_runtime
    ):
        switch_cmd = True if config.load_control_type == LOAD_TYPE_SWITCH else None
        return _build_decision(
            mode=state.active_mode,
            target_w=state.current_target_w,
            switch_on=switch_cmd,
            p14a_active=False,
            failsafe_triggered=False,
            p14a_limit_w=p_min_ems,
            state=state,
            now=inp.now,
        )

    # 4. Prio 2: PV-Eigenverbrauch mit Hysterese
    # grid_w > 0 = Netzbezug, grid_w < 0 = Netzeinspeisung -> surplus_w = -grid_w
    surplus_w = -inp.grid_w
    effective_surplus_w = surplus_w + (
        state.current_target_w if state.active_mode == MODE_PV_SURPLUS else 0.0
    )

    if state.active_mode == MODE_PV_SURPLUS:
        if effective_surplus_w >= config.pv_surplus_off_w:
            target = (
                config.load_max_power_w
                if config.load_control_type == LOAD_TYPE_SWITCH
                else _clamp(effective_surplus_w, config.pv_surplus_off_w, config.load_max_power_w)
            )
            switch_cmd = True if config.load_control_type == LOAD_TYPE_SWITCH else None
            return _build_decision(
                mode=MODE_PV_SURPLUS,
                target_w=target,
                switch_on=switch_cmd,
                p14a_active=False,
                failsafe_triggered=False,
                p14a_limit_w=p_min_ems,
                state=state,
                now=inp.now,
            )
    elif surplus_w >= config.pv_surplus_on_w:
        target = (
            config.load_max_power_w
            if config.load_control_type == LOAD_TYPE_SWITCH
            else _clamp(surplus_w, config.pv_surplus_on_w, config.load_max_power_w)
        )
        switch_cmd = True if config.load_control_type == LOAD_TYPE_SWITCH else None
        return _build_decision(
            mode=MODE_PV_SURPLUS,
            target_w=target,
            switch_on=switch_cmd,
            p14a_active=False,
            failsafe_triggered=False,
            p14a_limit_w=p_min_ems,
            state=state,
            now=inp.now,
        )

    # 5. Prio 3: Dynamischer Strompreis mit Hysterese
    if inp.price_ct is not None:
        if state.active_mode == MODE_DYNAMIC_PRICE:
            if inp.price_ct <= (config.price_threshold_ct + config.price_hysteresis_ct):
                switch_cmd = True if config.load_control_type == LOAD_TYPE_SWITCH else None
                return _build_decision(
                    mode=MODE_DYNAMIC_PRICE,
                    target_w=config.load_max_power_w,
                    switch_on=switch_cmd,
                    p14a_active=False,
                    failsafe_triggered=False,
                    p14a_limit_w=p_min_ems,
                    state=state,
                    now=inp.now,
                )
        elif inp.price_ct <= config.price_threshold_ct:
            switch_cmd = True if config.load_control_type == LOAD_TYPE_SWITCH else None
            return _build_decision(
                mode=MODE_DYNAMIC_PRICE,
                target_w=config.load_max_power_w,
                switch_on=switch_cmd,
                p14a_active=False,
                failsafe_triggered=False,
                p14a_limit_w=p_min_ems,
                state=state,
                now=inp.now,
            )

    # 6. Normalbetrieb / Standby
    if config.load_control_type == LOAD_TYPE_SWITCH:
        switch_cmd = None if config.protect_from_shutdown else False
    else:
        switch_cmd = None

    return _build_decision(
        mode=MODE_STANDBY,
        target_w=0.0,
        switch_on=switch_cmd,
        p14a_active=False,
        failsafe_triggered=False,
        p14a_limit_w=p_min_ems,
        state=state,
        now=inp.now,
    )
