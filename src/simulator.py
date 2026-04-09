"""Simulated MAVLink 2 XML telemetry server.

Runs a TCP server that streams XML documents conforming to the
``mavschema.xsd`` schema at configurable rates.  Each document is a
``<mavlink>`` envelope containing a single ``GLOBAL_POSITION_INT`` message
— the MAVLink message best suited for NMEA conversion (msg id 33).

The simulated drone flies a realistic figure-8 racetrack pattern over
Austin, TX so the GPS coordinates change every tick.

Wire format (length-prefixed):
    <4-byte big-endian uint32 length><xml payload>

This makes it trivial for the consumer to frame messages off a TCP stream.
"""

from __future__ import annotations

import asyncio
import logging
import math
import struct
import time
from datetime import datetime, timezone
from xml.etree.ElementTree import Element, SubElement, tostring

log = logging.getLogger(__name__)

# ── Flight Simulation Parameters ──────────────────────────────────
CENTER_LAT = 30.2672  # Austin, TX
CENTER_LON = -97.7431
RADIUS_DEG = 0.015  # ~1.7 km radius
ALTITUDE_MM = 150_000  # 150 m AGL
SPEED_MPS = 22.0  # ~50 mph
HEADING_RATE = 0.8  # rad/s angular rate for figure-8

# MAVLink message ID for GLOBAL_POSITION_INT
MSG_ID = 33


def _build_mavlink_xml(
    seq: int,
    lat_e7: int,
    lon_e7: int,
    alt_mm: int,
    relative_alt_mm: int,
    vx_cmps: int,
    vy_cmps: int,
    vz_cmps: int,
    hdg_cdeg: int,
    ts: datetime,
) -> bytes:
    """Build a MAVLink XML envelope containing GLOBAL_POSITION_INT.

    The XML conforms to mavschema.xsd: a ``<mavlink>`` root containing
    ``<messages>`` → ``<message>`` with typed ``<field>`` children.
    """
    mavlink = Element("mavlink")

    messages = SubElement(mavlink, "messages")
    msg = SubElement(messages, "message", attrib={"id": str(MSG_ID), "name": "GLOBAL_POSITION_INT"})
    SubElement(msg, "description").text = "Fused global position estimate"

    def _field(name: str, type_val: str, text: str, **attrs: str) -> None:
        merged_attrs = {"type": type_val, "name": name, **attrs}
        f = SubElement(msg, "field", attrib=merged_attrs)
        f.text = text

    # time_boot_ms — milliseconds since boot
    _field("time_boot_ms", "uint32_t", str(seq * 100), units="ms")
    _field("lat", "int32_t", str(lat_e7), units="degE7")
    _field("lon", "int32_t", str(lon_e7), units="degE7")
    _field("alt", "int32_t", str(alt_mm), units="mm")
    _field("relative_alt", "int32_t", str(relative_alt_mm), units="mm")
    _field("vx", "int16_t", str(vx_cmps), units="cm/s")
    _field("vy", "int16_t", str(vy_cmps), units="cm/s")
    _field("vz", "int16_t", str(vz_cmps), units="cm/s")
    _field("hdg", "uint16_t", str(hdg_cdeg), units="cdeg")

    return tostring(mavlink, encoding="unicode").encode("utf-8")


def _figure8_position(t: float) -> tuple[float, float, float, float]:
    """Return (lat, lon, heading_deg, speed_mps) for a figure-8 at time *t*."""
    # Lemniscate of Bernoulli parametric form
    sin_t = math.sin(t * HEADING_RATE)
    cos_t = math.cos(t * HEADING_RATE)
    denom = 1 + sin_t**2

    x = cos_t / denom
    y = sin_t * cos_t / denom

    lat = CENTER_LAT + y * RADIUS_DEG
    lon = CENTER_LON + x * RADIUS_DEG * 1.2  # stretch lon for visual clarity

    # Numerical heading from derivative
    dt = 0.001
    sin_t2 = math.sin((t + dt) * HEADING_RATE)
    cos_t2 = math.cos((t + dt) * HEADING_RATE)
    denom2 = 1 + sin_t2**2
    x2 = cos_t2 / denom2
    y2 = sin_t2 * cos_t2 / denom2

    dx = (x2 - x) / dt
    dy = (y2 - y) / dt
    heading = math.degrees(math.atan2(dx, dy)) % 360

    return lat, lon, heading, SPEED_MPS


async def _handle_client(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    rate_hz: float,
) -> None:
    """Stream simulated telemetry to a single connected client."""
    addr = writer.get_extra_info("peername")
    log.info("Client connected: %s", addr)
    seq = 0
    t0 = time.monotonic()
    interval = 1.0 / rate_hz if rate_hz > 0 else 0

    try:
        while True:
            elapsed = time.monotonic() - t0
            lat, lon, hdg, spd = _figure8_position(elapsed)
            utc_now = datetime.now(timezone.utc)

            # Convert to MAVLink integer encodings
            lat_e7 = int(lat * 1e7)
            lon_e7 = int(lon * 1e7)
            hdg_cdeg = int(hdg * 100)
            vx_cmps = int(spd * math.cos(math.radians(hdg)) * 100)
            vy_cmps = int(spd * math.sin(math.radians(hdg)) * 100)

            payload = _build_mavlink_xml(
                seq=seq,
                lat_e7=lat_e7,
                lon_e7=lon_e7,
                alt_mm=ALTITUDE_MM,
                relative_alt_mm=ALTITUDE_MM,
                vx_cmps=vx_cmps,
                vy_cmps=vy_cmps,
                vz_cmps=0,
                hdg_cdeg=hdg_cdeg,
                ts=utc_now,
            )

            # Length-prefixed framing
            header = struct.pack("!I", len(payload))
            writer.write(header + payload)
            await writer.drain()

            seq += 1
            
            if interval > 0:
                await asyncio.sleep(interval)
            else:
                await asyncio.sleep(0)  # Yield to the asyncio event loop

    except (
        ConnectionResetError,
        ConnectionAbortedError,
        BrokenPipeError,
        asyncio.CancelledError,
    ):
        log.info("Client disconnected: %s", addr)
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
            pass  # Socket already torn down


async def run_simulator(
    host: str = "127.0.0.1", port: int = 14550, rate_hz: float = 50.0
) -> None:
    """Start the TCP MAVLink XML simulator server.

    Parameters
    ----------
    host : str
        Bind address.
    port : int
        TCP port (14550 is a common MAVLink port).
    rate_hz : float
        Messages per second per client.  50 Hz is a typical high-rate
        MAVLink telemetry stream.
    """
    server = await asyncio.start_server(
        lambda r, w: _handle_client(r, w, rate_hz),
        host,
        port,
    )
    addrs = ", ".join(str(s.getsockname()) for s in server.sockets)
    log.info("MAVLink XML simulator serving on %s @ %.0f Hz", addrs, rate_hz)

    async with server:
        await server.serve_forever()
