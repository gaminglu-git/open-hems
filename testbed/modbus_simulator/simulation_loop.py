"""Typtag-Player für das 3-Modi-Experiment (A: Ungesteuert, B: Open-HEMS, C: Cloud-HEMS)."""

from __future__ import annotations

import argparse
import asyncio
import csv
import logging
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from server import ModbusPlantServer, PlantRegisters

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
_LOGGER = logging.getLogger("simulation_loop")


@dataclass(frozen=True)
class ProfileRow:
    """Ein Zeitschritt aus der Typtag-CSV."""

    minute: int
    pv_power_w: int
    house_load_w: int
    epex_price_ct: float
    p14a_event: int


def load_profile(csv_path: Path) -> list[ProfileRow]:
    """Lädt ein Typtag-Profil aus einer CSV-Datei."""
    rows: list[ProfileRow] = []
    with csv_path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append(
                ProfileRow(
                    minute=int(row["minute"]),
                    pv_power_w=int(float(row["pv_power_w"])),
                    house_load_w=int(float(row["house_load_w"])),
                    epex_price_ct=float(row["epex_price_ct"]),
                    p14a_event=int(row["p14a_event"]),
                )
            )
    return rows


async def run_simulation(
    server: ModbusPlantServer,
    profile: list[ProfileRow],
    mode: str,
    speedup: float,
    cloud_latency_ms: int,
    offline_at_minute: int | None,
) -> None:
    """Spielt das Profil ab und aktualisiert die Modbus-Register im Sekundentakt."""
    pending_cloud_cmds: deque[tuple[float, int]] = deque()
    active_load_w = 0
    loop = asyncio.get_running_loop()

    for idx, row in enumerate(profile):
        next_minute = profile[idx + 1].minute if idx + 1 < len(profile) else row.minute + 15
        duration_sec = max(1.0, ((next_minute - row.minute) * 60.0) / speedup)
        step_end = loop.time() + duration_sec

        _LOGGER.info(
            "Minute %04d | Modus=%s | PV=%d W | Haus=%d W | Preis=%.2f ct | §14a=%d",
            row.minute,
            mode,
            row.pv_power_w,
            row.house_load_w,
            row.epex_price_ct,
            row.p14a_event,
        )

        while loop.time() < step_end:
            now_mono = loop.time()
            ha_setpoint = server.read_load_setpoint_w()

            if mode == "A":
                # Ungesteuerter Basisbetrieb: festes Abend-Ladefenster (18:00–21:00)
                active_load_w = 11000 if 1080 <= row.minute < 1260 else 0
            elif mode == "B":
                # Open-HEMS: lokale, verzögerungsfreie Übernahme
                active_load_w = ha_setpoint
            elif mode == "C":
                # Emuliertes Cloud-HEMS: Latenz + gezielter Offline-Ausfall
                is_offline = offline_at_minute is not None and row.minute >= offline_at_minute
                if not is_offline:
                    deliver_at = now_mono + (cloud_latency_ms / 1000.0)
                    if not pending_cloud_cmds or pending_cloud_cmds[-1][1] != ha_setpoint:
                        pending_cloud_cmds.append((deliver_at, ha_setpoint))
                while pending_cloud_cmds and pending_cloud_cmds[0][0] <= now_mono:
                    _, cmd_val = pending_cloud_cmds.popleft()
                    if not is_offline:
                        active_load_w = cmd_val

            grid_w = row.house_load_w + active_load_w - row.pv_power_w
            server.update_measurements(
                PlantRegisters(
                    grid_power_w=grid_w,
                    pv_power_w=row.pv_power_w,
                    house_load_w=row.house_load_w,
                    battery_soc_tenths=500,
                    epex_price_hundredths_ct=int(round(row.epex_price_ct * 100)),
                    load_actual_w=active_load_w,
                )
            )
            await asyncio.sleep(0.5)


async def main() -> None:
    parser = argparse.ArgumentParser(description="Open-HEMS Modbus-TCP-Simulator")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=5020)
    parser.add_argument("--mode", choices=["A", "B", "C"], default="B")
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--speedup", type=float, default=60.0)
    parser.add_argument("--cloud-latency-ms", type=int, default=3000)
    parser.add_argument("--offline-at-minute", type=int, default=None)
    args = parser.parse_args()

    profile = load_profile(args.profile)
    server = ModbusPlantServer(host=args.host, port=args.port)

    await asyncio.gather(
        server.start(),
        run_simulation(
            server=server,
            profile=profile,
            mode=args.mode,
            speedup=args.speedup,
            cloud_latency_ms=args.cloud_latency_ms,
            offline_at_minute=args.offline_at_minute,
        ),
    )


if __name__ == "__main__":
    asyncio.run(main())
