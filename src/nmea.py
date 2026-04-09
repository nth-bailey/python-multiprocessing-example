"""NMEA 0183 $GPRMC sentence builder.

$GPRMC (Recommended Minimum Specific GNSS Data) is the single best NMEA
sentence for MAVLink telemetry conversion because it packs:
  - UTC time
  - Fix status (A=active, V=void)
  - Latitude / Longitude (DDMM.MMMMM format)
  - Speed Over Ground (knots)
  - Course Over Ground (degrees true)
  - Date (ddmmyy)
  - Magnetic variation (optional)
  - FAA mode indicator

into one compact, universally-supported sentence.

Spec reference:
  $GPRMC,<time>,<status>,<lat>,<N/S>,<lon>,<E/W>,<sog>,<cog>,<date>,<mv>,<mvE/W>,<mode>*<cs>
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True, slots=True)
class RMCFields:
    """Strongly-typed intermediate representation of an RMC sentence."""

    utc_time: str  # HHMMSS.SSS
    status: str  # A (active) | V (void)
    lat_ddmm: str  # DDMM.MMMMM
    lat_dir: str  # N | S
    lon_dddmm: str  # DDDMM.MMMMM
    lon_dir: str  # E | W
    speed_knots: str  # SOG in knots
    course_deg: str  # COG in degrees true
    date_ddmmyy: str  # DDMMYY
    mag_var: str = ""  # magnetic variation (optional)
    mag_var_dir: str = ""
    mode: str = "A"  # A=autonomous, D=differential, N=no fix


def _nmea_checksum(sentence_body: str) -> str:
    """XOR checksum of all characters between '$' and '*'."""
    return (
        f"{functools.reduce(lambda a, b: a ^ b, (ord(c) for c in sentence_body)):02X}"
    )


def decimal_degrees_to_nmea_lat(dd: float) -> tuple[str, str]:
    """Convert decimal-degree latitude → (DDMM.MMMMM, N/S)."""
    direction = "N" if dd >= 0 else "S"
    dd = abs(dd)
    degrees = int(dd)
    minutes = (dd - degrees) * 60.0
    return f"{degrees:02d}{minutes:08.5f}", direction  # e.g. "3723.04600"


def decimal_degrees_to_nmea_lon(dd: float) -> tuple[str, str]:
    """Convert decimal-degree longitude → (DDDMM.MMMMM, E/W)."""
    direction = "E" if dd >= 0 else "W"
    dd = abs(dd)
    degrees = int(dd)
    minutes = (dd - degrees) * 60.0
    return f"{degrees:03d}{minutes:08.5f}", direction  # e.g. "12202.12345"


def mps_to_knots(mps: float) -> float:
    """Metres-per-second → knots."""
    return mps * 1.943_844


def build_rmc(
    lat_deg: float,
    lon_deg: float,
    speed_mps: float,
    course_deg: float,
    utc: datetime | None = None,
    status: str = "A",
    mode: str = "A",
) -> str:
    """Build a complete ``$GPRMC`` sentence string from physical quantities.

    Parameters
    ----------
    lat_deg : float
        Latitude in decimal degrees (positive = North).
    lon_deg : float
        Longitude in decimal degrees (positive = East).
    speed_mps : float
        Speed over ground in **metres per second** (MAVLink native).
    course_deg : float
        Course over ground in degrees true [0, 360).
    utc : datetime, optional
        Timestamp (defaults to ``datetime.now(timezone.utc)``).
    status : str
        'A' for active / valid fix, 'V' for void / warning.
    mode : str
        FAA mode indicator ('A' autonomous, 'D' differential, 'N' no fix).

    Returns
    -------
    str
        A full NMEA sentence including ``$`` prefix and ``*CC\\r\\n`` suffix.
    """
    if utc is None:
        utc = datetime.now(timezone.utc)

    lat_str, lat_dir = decimal_degrees_to_nmea_lat(lat_deg)
    lon_str, lon_dir = decimal_degrees_to_nmea_lon(lon_deg)
    sog = mps_to_knots(speed_mps)

    fields = RMCFields(
        utc_time=utc.strftime("%H%M%S") + f".{utc.microsecond // 1000:03d}",
        status=status,
        lat_ddmm=lat_str,
        lat_dir=lat_dir,
        lon_dddmm=lon_str,
        lon_dir=lon_dir,
        speed_knots=f"{sog:.2f}",
        course_deg=f"{course_deg:.2f}",
        date_ddmmyy=utc.strftime("%d%m%y"),
        mode=mode,
    )

    body = ",".join(
        [
            "GPRMC",
            fields.utc_time,
            fields.status,
            fields.lat_ddmm,
            fields.lat_dir,
            fields.lon_dddmm,
            fields.lon_dir,
            fields.speed_knots,
            fields.course_deg,
            fields.date_ddmmyy,
            fields.mag_var,
            fields.mag_var_dir,
            fields.mode,
        ]
    )

    cs = _nmea_checksum(body)
    return f"${body}*{cs}\r\n"
