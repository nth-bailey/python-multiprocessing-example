import pytest
from datetime import datetime, timezone
from src.nmea import (
    _nmea_checksum,
    decimal_degrees_to_nmea_lat,
    decimal_degrees_to_nmea_lon,
    mps_to_knots,
    build_rmc,
)


def test_nmea_checksum():
    body = "GPRMC,043844.123,A,3016.03200,N,09744.58600,W,42.77,135.42,090426,,,A"
    assert _nmea_checksum(body) == "4D"


def test_lat_conversion():
    # 30.2672 degrees North -> 30 degrees, 0.2672 * 60 minutes
    # 0.2672 * 60 = 16.03200
    lat_str, dir_str = decimal_degrees_to_nmea_lat(30.2672)
    assert lat_str == "3016.03200"
    assert dir_str == "N"

    # Negative latitude (South)
    lat_str_s, dir_str_s = decimal_degrees_to_nmea_lat(-45.5)
    assert lat_str_s == "4530.00000"
    assert dir_str_s == "S"


def test_lon_conversion():
    # -97.7431 degrees West -> 97 degrees, 0.7431 * 60 minutes
    # 0.7431 * 60 = 44.58600
    lon_str, dir_str = decimal_degrees_to_nmea_lon(-97.7431)
    assert lon_str == "09744.58600"
    assert dir_str == "W"

    # Positive longitude (East)
    lon_str_e, dir_str_e = decimal_degrees_to_nmea_lon(150.25)
    assert lon_str_e == "15015.00000"
    assert dir_str_e == "E"


def test_mps_to_knots():
    # 1 m/s = ~1.94384 knots
    assert mps_to_knots(1.0) == pytest.approx(1.94384, rel=1e-4)
    assert mps_to_knots(22.0) == pytest.approx(42.76456, rel=1e-4)


def test_build_rmc():
    dt = datetime(2026, 4, 9, 4, 38, 44, 123456, tzinfo=timezone.utc)

    # Austin TX ~30.2672 N, 97.7431 W, going SE at 22 m/s
    rmc = build_rmc(
        lat_deg=30.2672, lon_deg=-97.7431, speed_mps=22.0, course_deg=135.42, utc=dt
    )

    assert rmc.startswith(
        "$GPRMC,043844.123,A,3016.03200,N,09744.58600,W,42.76,135.42,090426,,,A*"
    )
    assert rmc.endswith("\r\n")

    # Verify checksum matches
    body = rmc[1:-5]  # Strip $ and *CC\r\n
    chksum = rmc[-4:-2]
    assert _nmea_checksum(body) == chksum
