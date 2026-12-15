"""Strukturiertes JSONL-Messlogging für die Evaluation in der Bachelorarbeit."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class MetricsRecord:
    """Ein einzelner Messpunkt im Open-HEMS-Auswertungslog."""

    timestamp_iso: str
    experiment_mode: str
    grid_w: float
    pv_w: float
    price_ct: float | None
    p14a_input: str | None
    decision_mode: str
    target_w: float
    p14a_active: bool
    failsafe_triggered: bool
    action_latency_ms: float | None = None


class MetricsLogger:
    """Schreibt Messpunkte zeilenweise als JSONL (für Executor-Thread in HA geeignet)."""

    def __init__(self, log_path: Path) -> None:
        self._log_path = log_path

    @property
    def log_path(self) -> Path:
        """Gibt den Pfad zur Logdatei zurück."""
        return self._log_path

    def append(self, record: MetricsRecord) -> None:
        """Hängt einen Messpunkt als JSON-Zeile an die Logdatei an."""
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(asdict(record), ensure_ascii=False)
        with self._log_path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
