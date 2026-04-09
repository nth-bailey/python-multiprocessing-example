import json
import pytest
import asyncio
import threading
import multiprocessing as mp
from src.simulator import run_simulator
from src.pipeline import run_pipeline


@pytest.fixture(scope="module")
def setup_multiprocessing():
    if mp.get_start_method(allow_none=True) is None:
        mp.set_start_method("spawn")


def _run_sim_thread():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(
            run_simulator(host="127.0.0.1", port=14551, rate_hz=200.0)
        )
    except asyncio.CancelledError, ConnectionAbortedError:
        pass
    finally:
        loop.close()


def test_pipeline_end_to_end(tmp_path, setup_multiprocessing):
    """Run a small pipeline end-to-end and verify the output jsonl."""
    # Use a custom port to avoid conflict with anything else running
    port = 14551
    output_file = tmp_path / "test_output.jsonl"

    # Start simulator thread
    sim_thread = threading.Thread(target=_run_sim_thread, daemon=True)
    sim_thread.start()

    # Run pipeline for just 100 messages
    run_pipeline(
        host="127.0.0.1",
        port=port,
        num_workers=2,
        max_messages=100,
        output_path=str(output_file),
    )

    # Verify the output
    assert output_file.exists()

    # Read the output lines
    with open(output_file, "r", encoding="utf-8") as f:
        lines = f.readlines()

    assert len(lines) == 100

    # Parse the first JSON line and verify its fields
    first_record = json.loads(lines[0])
    assert "timestamp_utc" in first_record
    assert first_record["mavlink_msg_name"] == "GLOBAL_POSITION_INT"
    assert "lat_deg" in first_record
    assert "lon_deg" in first_record
    assert "speed_mps" in first_record
    assert "nmea_sentence" in first_record
    assert first_record["nmea_sentence"].startswith("$GPRMC")
