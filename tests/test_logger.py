"""Unit-Tests für den strukturierten MetricsLogger."""

from __future__ import annotations

import json
from pathlib import Path

from custom_components.open_hems.logger import MetricsLogger, MetricsRecord


def test_metrics_logger_writes_valid_jsonl(tmp_path: Path) -> None:
    """Prüft das Schreiben und Format der JSONL-Messzeilen."""
    log_file = tmp_path / "open_hems_metrics.jsonl"
    logger = MetricsLogger(log_file)

    record = MetricsRecord(
        timestamp_iso="2026-06-15T12:00:00.123456+00:00",
        experiment_mode="B_OPEN_HEMS",
        grid_w=-2500.0,
        pv_w=4200.0,
        price_ct=12.4,
        p14a_input="off",
        decision_mode="PV_SURPLUS",
        target_w=2500.0,
        p14a_active=False,
        failsafe_triggered=False,
        action_latency_ms=42.5,
    )
    logger.append(record)

    lines = log_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    parsed = json.loads(lines[0])
    assert parsed["experiment_mode"] == "B_OPEN_HEMS"
    assert parsed["decision_mode"] == "PV_SURPLUS"
    assert parsed["action_latency_ms"] == 42.5
