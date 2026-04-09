import pytest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from src.simulator import _build_mavlink_xml, _figure8_position


def test_figure8_position():
    lat, lon, hdg, spd = _figure8_position(0.0)
    # Figure 8 starts at center lat, offset longitude because of lemniscate properties
    assert lat == pytest.approx(30.2672, abs=0.01)
    assert hdg >= 0 and hdg < 360
    assert spd == 22.0


def test_build_mavlink_xml():
    ts = datetime(2026, 4, 9, 4, 38, 44, tzinfo=timezone.utc)
    xml_bytes = _build_mavlink_xml(
        seq=5,
        lat_e7=302672000,
        lon_e7=-977431000,
        alt_mm=150000,
        relative_alt_mm=150000,
        vx_cmps=2200,
        vy_cmps=0,
        vz_cmps=0,
        hdg_cdeg=13542,
        ts=ts,
    )

    # Verify it parses as valid XML and structure matches expectations
    root = ET.fromstring(xml_bytes)
    assert root.tag == "mavlink"

    messages = list(root)
    assert len(messages) == 1
    assert messages[0].tag == "messages"

    msg = list(messages[0])[0]
    assert msg.attrib.get("name") == "GLOBAL_POSITION_INT"

    fields = {f.attrib["name"]: f.text for f in msg.findall("field")}
    assert fields["lat"] == "302672000"
    assert fields["lon"] == "-977431000"
    assert fields["vx"] == "2200"
    assert fields["hdg"] == "13542"
