"""Carries readings from a Bluetooth blood pressure monitor to NearFly Edge.

    pip install "nearfly-edge[bluetooth]"
    nearfly-blood-pressure

Works with monitors that use the Bluetooth standard (Blood Pressure Service 0x1810). It passes on what the monitor
reports and nothing more: it does not judge a value, raise an alarm or give advice, and it is not for emergencies.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import math
import struct
from typing import Optional

from . import NearFlyEdge, NearFlyError

SERVICE = "00001810-0000-1000-8000-00805f9b34fb"
MEASUREMENT = "00002a35-0000-1000-8000-00805f9b34fb"
STREAM = "blood-pressure"


def sfloat(raw: int) -> Optional[float]:
    """IEEE 11073 16-bit number: 4 bits exponent, 12 bits mantissa, both signed. None = the monitor has no value."""
    if raw in (0x07FF, 0x0800, 0x07FE, 0x0802, 0x0801):
        return None
    mantissa, exponent = raw & 0x0FFF, raw >> 12
    mantissa -= 0x1000 if mantissa >= 0x0800 else 0
    exponent -= 0x10 if exponent >= 8 else 0
    v = mantissa * 10.0**exponent
    return int(v) if v == math.floor(v) else round(v, max(0, -exponent))


def parse(data: bytes) -> dict:
    """One Blood Pressure Measurement (0x2A35), exactly as the monitor reports it."""
    b = bytes(data)
    if len(b) < 7:
        raise ValueError("too short for a blood pressure measurement")
    flags, sys, dia, mean = struct.unpack_from("<BHHH", b)
    need = 7 + (7 if flags & 2 else 0) + (2 if flags & 4 else 0) + (1 if flags & 8 else 0) + (2 if flags & 16 else 0)
    if len(b) < need:
        raise ValueError("the measurement is cut off")
    out = {"systolic": sfloat(sys), "diastolic": sfloat(dia), "mean": sfloat(mean), "unit": "kPa" if flags & 1 else "mmHg"}
    i = 7
    if flags & 2:
        y, mo, d, h, mi, s = struct.unpack_from("<HBBBBB", b, i)
        i += 7
        if y and mo and d:
            out["monitorTime"] = f"{y:04d}-{mo:02d}-{d:02d}T{h:02d}:{mi:02d}:{s:02d}"  # the monitor's own clock, no time zone
    if flags & 4:
        out["pulse"] = sfloat(struct.unpack_from("<H", b, i)[0])
        i += 2
    if flags & 8:
        if b[i] != 255:
            out["user"] = b[i]
        i += 1
    if flags & 16:
        out["status"] = struct.unpack_from("<H", b, i)[0]  # the monitor's status bits, untouched
    return out


def reading_id(address: str, data: bytes) -> str:
    """Monitors send stored measurements again. The same one gets the same id, so it is kept once."""
    return "bp-" + hashlib.sha256(address.lower().encode() + b"|" + bytes(data)).hexdigest()[:32]


async def run(edge: NearFlyEdge, address: Optional[str], show=print) -> None:
    try:
        from bleak import BleakClient, BleakScanner
    except ImportError:
        raise SystemExit('Bluetooth support is missing: pip install "nearfly-edge[bluetooth]"') from None
    show("Waiting for a blood pressure monitor. Take a measurement, or press its Bluetooth button.")
    while True:
        def wanted(d, adv):
            return d.address.lower() == address.lower() if address else SERVICE in [u.lower() for u in adv.service_uuids]

        dev = await BleakScanner.find_device_by_filter(wanted, timeout=30)
        if not dev:
            continue
        gone, queue = asyncio.Event(), asyncio.Queue()
        try:
            async with BleakClient(dev, disconnected_callback=lambda _: gone.set()) as c:
                await c.start_notify(MEASUREMENT, lambda _, d: queue.put_nowait(bytes(d)))
                while not (gone.is_set() and queue.empty()):
                    try:
                        raw = await asyncio.wait_for(queue.get(), 1)
                    except asyncio.TimeoutError:
                        continue
                    try:
                        v = parse(raw)
                    except ValueError as e:
                        show(f"Skipped: {e}")
                        continue
                    v["monitor"] = dev.name or dev.address
                    while True:  # never lose one because Edge is restarting
                        try:
                            edge.send(STREAM, v, id=reading_id(dev.address, raw))
                            break
                        except NearFlyError as e:
                            show(str(e))
                            await asyncio.sleep(3)
                    show(f"{v['systolic']}/{v['diastolic']} {v['unit']}" + (f", pulse {v['pulse']}" if v.get("pulse") else ""))
        except Exception as e:  # out of reach or switched off: monitors do that after every measurement
            show(f"The monitor is gone ({type(e).__name__}). Waiting for it again.")
        await asyncio.sleep(1)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--address", help="only this monitor")
    p.add_argument("--try", dest="sample", action="store_true", help="send one made-up measurement, marked as a test, without a monitor")
    a = p.parse_args()
    edge = NearFlyEdge()
    if a.sample:
        raw = bytes([0x04]) + struct.pack("<HHHH", 120, 80, 93, 72)
        print("Sent a test reading:", edge.send(STREAM, {**parse(raw), "monitor": "Test, not a real measurement", "test": True}))
        return
    try:
        asyncio.run(run(edge, a.address))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
