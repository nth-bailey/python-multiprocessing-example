# MAVLink XML → NMEA Multiprocessing Pipeline

A Python 3.14 multiprocessing demo that ingests high-rate simulated MAVLink 2 telemetry over TCP, deserializes it using **xsdata-generated dataclasses**, converts to NMEA `$GPRMC` sentences, and appends structured results to a JSONL file.

## Architecture

```
TCP Simulator (50 Hz)
     │ length-prefixed MAVLink XML
     ▼
┌─────────────┐
│   Reader    │ ──► raw_queue (bounded)
│  Process    │
└─────────────┘
       │
       ├──────────────┬──────────────┐
       ▼              ▼              ▼
┌───────────┐  ┌───────────┐  ┌───────────┐
│ Worker 0  │  │ Worker 1  │  │ Worker N  │
│ XML→NMEA  │  │ XML→NMEA  │  │ XML→NMEA  │
└───────────┘  └───────────┘  └───────────┘
       │              │              │
       └──────────────┼──────────────┘
                      ▼
              result_queue (bounded)
                      │
                      ▼
              ┌─────────────┐
              │   Writer    │ ──► output.jsonl
              │  Process    │
              └─────────────┘
```

## Key Technologies

| Component | Technology |
|---|---|
| Python version | 3.14 |
| Package manager | [uv](https://docs.astral.sh/uv/) |
| Schema binding | [xsdata](https://xsdata.readthedocs.io/) — generates `@dataclass` models from `mavschema.xsd` |
| NMEA output | `$GPRMC` (Recommended Minimum) — best single sentence for position + speed + course + time |
| Transport | TCP with length-prefixed framing |
| Concurrency | `multiprocessing` with bounded `Queue` and poison-pill shutdown |
| Serialization | JSONL (one JSON object per line, append-only) |

## Quick Start

```bash
# Clone and enter the project
cd python-multiprocessing-example

# Install dependencies (Python 3.14 required)
uv sync

# Run the full demo (simulator + pipeline, 10k messages)
uv run python main.py

# Crank it up — 50k messages at 100 Hz with 6 workers
uv run python main.py --messages 50000 --rate 100 --workers 6

# Run simulator and pipeline separately (two terminals)
uv run python main.py --mode simulator --rate 100
uv run python main.py --mode pipeline --messages 20000
```

## CLI Options

| Flag | Default | Description |
|---|---|---|
| `--mode` | `both` | `both`, `simulator`, or `pipeline` |
| `--host` | `127.0.0.1` | TCP bind/connect address |
| `--port` | `14550` | TCP port |
| `--rate` | `50` | Simulator messages/second |
| `--workers` | auto | Worker processes (defaults to `min(cpu_count, 8)`) |
| `--messages` | `10000` | Messages to process before shutdown |
| `--output` | `output.jsonl` | JSONL output file path |

## Generated Dataclasses

The `src/mavlink_models/` package is auto-generated from the [MAVLink schema](https://github.com/ArduPilot/pymavlink/blob/master/generator/mavschema.xsd) using xsdata:

```bash
uv run xsdata generate mavschema.xsd --package src.mavlink_models
```

This produces strongly-typed Python `@dataclass` models for the full MAVLink XML structure: `Mavlink`, `Message`, `FieldType`, `Entry`, `EnumType`, etc.

## Why GPRMC?

`$GPRMC` (Recommended Minimum Specific GNSS Data) is the optimal single NMEA sentence for MAVLink conversion because it packs **position, speed, course, date, and time** into one compact, universally-supported line:

```
$GPRMC,143042.000,A,3016.03200,N,09744.58600,W,42.77,135.42,090426,,,A*5F
```

| Field | MAVLink Source |
|---|---|
| Position (lat/lon) | `GLOBAL_POSITION_INT.lat/lon` (degE7 → DDMM.MMMMM) |
| Speed over ground | `sqrt(vx² + vy²)` (cm/s → knots) |
| Course over ground | `GLOBAL_POSITION_INT.hdg` (cdeg → degrees) |
| UTC time + date | System clock at processing time |

## Output Format (JSONL)

Each line in `output.jsonl` is a self-contained JSON object:

```json
{"timestamp_utc":"2026-04-09T04:38:44.123456+00:00","mavlink_msg_id":33,"mavlink_msg_name":"GLOBAL_POSITION_INT","lat_deg":30.2672,"lon_deg":-97.7431,"alt_m":150.0,"speed_mps":22.0,"heading_deg":135.42,"nmea_sentence":"$GPRMC,043844.123,A,3016.03200,N,09744.58600,W,42.77,135.42,090426,,,A*5F","worker_pid":12345,"processing_time_us":87}
```

## Profiling with VizTracer

This project integrates cleanly with [VizTracer](https://github.com/gaogaotiantian/viztracer) for high-performance profiling across all spawned multiprocessing workers.

To profile a sample run and visualize the multiprocessing execution footprint:

```bash
uv run viztracer main.py --messages 5000
```
This will automatically track process scheduling, lock wait times, and function boundaries. Output will save as a `result.json` file which you can open dynamically in any browser using:
```bash
uv run vizviewer result.json
```

> [!TIP]
> **Benchmarking True Throughput**
> If your profiling graph shows workers spending large amounts of time in `_winapi.WaitForMultipleObjects`, your Python workers are actually sitting totally idle waiting for the Simulator clock! 
> 
> To unleash the true max speed boundary of the pipeline and prevent worker starvation, set the TCP simulator delay to zero:
> ```bash
> uv run viztracer main.py --messages 10000 --rate 0 --workers 4
> ```

## License

MIT
