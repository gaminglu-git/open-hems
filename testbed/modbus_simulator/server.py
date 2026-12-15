"""Asynchroner Modbus-TCP-Simulator für das Open-HEMS Hybrid-Testbed."""

from __future__ import annotations

import logging
import struct
from dataclasses import dataclass

from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusServerContext,
    ModbusSlaveContext,
)
from pymodbus.server import StartAsyncTcpServer

_LOGGER = logging.getLogger(__name__)


def _encode_int32(value: int) -> list[int]:
    raw = struct.pack(">i", int(value))
    return list(struct.unpack(">HH", raw))


def _encode_uint32(value: int) -> list[int]:
    raw = struct.pack(">I", max(0, int(value)))
    return list(struct.unpack(">HH", raw))


def _encode_int16(value: int) -> int:
    return struct.unpack(">H", struct.pack(">h", int(value)))[0]


@dataclass
class PlantRegisters:
    """Aktueller Anlagenzustand für die Modbus-Register-Map."""

    grid_power_w: int = 0
    pv_power_w: int = 0
    house_load_w: int = 400
    battery_soc_tenths: int = 500  # 50.0 %
    epex_price_hundredths_ct: int = 1800  # 18.00 ct/kWh
    load_actual_w: int = 0


class ModbusPlantServer:
    """Kapselt den pymodbus-Datastore und liest/schreibt Register nach Spezifikation."""

    def __init__(self, host: str = "0.0.0.0", port: int = 5020) -> None:
        self.host = host
        self.port = port
        # Adressen 0..15 (entspricht 40001..40016)
        self._hr_block = ModbusSequentialDataBlock(0, [0] * 16)
        self._slave = ModbusSlaveContext(hr=self._hr_block, ir=self._hr_block)
        self.context = ModbusServerContext(slaves={1: self._slave}, single=False)

    def update_measurements(self, reg: PlantRegisters) -> None:
        """Schreibt aktuelle Messwerte in die Register 40001..40007 und 40011."""
        grid_hi, grid_lo = _encode_int32(reg.grid_power_w)
        pv_hi, pv_lo = _encode_uint32(reg.pv_power_w)
        price_u16 = _encode_int16(reg.epex_price_hundredths_ct)

        self._hr_block.setValues(0, [grid_hi, grid_lo, pv_hi, pv_lo])
        self._hr_block.setValues(4, [max(0, int(reg.house_load_w))])
        self._hr_block.setValues(5, [max(0, min(1000, int(reg.battery_soc_tenths)))])
        self._hr_block.setValues(6, [price_u16])
        self._hr_block.setValues(10, [max(0, int(reg.load_actual_w))])

    def read_load_setpoint_w(self) -> int:
        """Liest den von Home Assistant geschriebenen Sollwert aus Register 40010 (Index 9)."""
        values = self._hr_block.getValues(9, 1)
        return int(values[0])

    async def start(self) -> None:
        """Startet den Modbus-TCP-Server."""
        _LOGGER.info("Starte Modbus-TCP-Simulator auf %s:%s", self.host, self.port)
        await StartAsyncTcpServer(context=self.context, address=(self.host, self.port))
