"""Multiprocessing pipeline: MAVLink XML → NMEA GPRMC → JSONL.

Architecture
============

::

    TCP Stream ──► [Reader Process] ──► raw_queue
                                            │
                                ┌───────────┼───────────┐
                                ▼           ▼           ▼
                        [Worker 1]   [Worker 2]   [Worker N]
                         XML parse    XML parse    XML parse
                         → NMEA       → NMEA       → NMEA
                                │           │           │
                                └───────────┼───────────┘
                                            ▼
                                      result_queue
                                            │
                                            ▼
                                   [Writer Process]
                                   append to .jsonl

The ``Reader`` process connects to the simulator over TCP, frames the
length-prefixed messages, and pushes raw XML bytes into ``raw_queue``.

``N`` worker processes pull from ``raw_queue``, deserialize the XML into
the **xsdata-generated** ``Mavlink`` dataclass, extract
``GLOBAL_POSITION_INT`` fields, convert them to a ``$GPRMC`` NMEA
sentence, and push structured results into ``result_queue``.

The ``Writer`` process drains ``result_queue`` and appends each record
as a JSON line to the output file, using only ``io`` append operations
for safe concurrent write.

Poison pills (``None`` sentinels) propagate graceful shutdown through
the queues.
"""

from __future__ import annotations

import io
import json
import logging
import os
import socket
import struct
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from multiprocessing import Process, Queue
from typing import Any

from rich.logging import RichHandler
from xsdata.formats.dataclass.parsers import XmlParser

from src.mavlink_models.mavschema import Mavlink, Message
from src.nmea import build_rmc

# Set up logging for Windows spawned processes
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    datefmt="[%X]",
    handlers=[RichHandler(rich_tracebacks=True, markup=True)],
)
log = logging.getLogger(__name__)

# Sentinel value to signal shutdown
_POISON = None

# ────────────────────────────────────────────────────────────────────
# Data model for one pipeline result
# ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class PipelineResult:
    """One processed record ready for JSONL serialisation."""

    timestamp_utc: str
    mavlink_msg_id: int
    mavlink_msg_name: str
    lat_deg: float
    lon_deg: float
    alt_m: float
    speed_mps: float
    heading_deg: float
    nmea_sentence: str
    worker_pid: int
    processing_time_us: int


# ────────────────────────────────────────────────────────────────────
# Reader Process — connects to TCP, frames messages, feeds raw_queue
# ────────────────────────────────────────────────────────────────────


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    """Read exactly *n* bytes from *sock* or raise ``ConnectionError``."""
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("Socket closed before full read")
        buf.extend(chunk)
    return bytes(buf)


def reader_process(
    raw_queue: Queue[bytes | None],
    host: str,
    port: int,
    max_messages: int,
    num_workers: int,
) -> None:
    """Connect to the simulator, frame messages, push to *raw_queue*.

    After *max_messages* have been read (or the connection drops), send
    one poison pill per worker so they can shut down cleanly.
    """
    pid = os.getpid()
    log.info("[Reader  PID=%d] connecting to %s:%s ...", pid, host, port)

    # Retry connection with backoff
    for attempt in range(10):
        try:
            sock = socket.create_connection((host, port), timeout=5)
            break
        except OSError:
            wait = min(0.2 * (2**attempt), 5.0)
            log.debug(
                "[Reader] connect attempt %d failed, retrying in %.1fs",
                attempt + 1,
                wait,
            )
            time.sleep(wait)
    else:
        log.error("[Reader] could not connect after 10 attempts, aborting")
        for _ in range(num_workers):
            raw_queue.put(_POISON)
        return

    log.info(
        "[Reader  PID=%d] connected - streaming up to %d messages", pid, max_messages
    )
    received = 0

    try:
        while received < max_messages:
            # Read 4-byte length header
            header = _recv_exact(sock, 4)
            (length,) = struct.unpack("!I", header)

            # Read payload
            payload = _recv_exact(sock, length)
            raw_queue.put(payload)
            received += 1

            if received % 1_000 == 0:
                log.info("[Reader] %d messages received", received)

    except (ConnectionError, OSError) as exc:
        log.warning("[Reader] connection lost after %d messages: %s", received, exc)
    finally:
        sock.close()
        log.info(
            "[Reader  PID=%d] done - %d messages read, sending poison pills",
            pid,
            received,
        )
        for _ in range(num_workers):
            raw_queue.put(_POISON)


# ────────────────────────────────────────────────────────────────────
# Worker Process — XML deserialise → NMEA transform → result_queue
# ────────────────────────────────────────────────────────────────────


def _extract_field_value(msg: Message, field_name: str) -> str | None:
    """Pull a named <field> text value from a parsed Message dataclass."""
    for f in msg.field_value:
        if f.name == field_name:
            # xsdata stores mixed text content in `content`
            for item in f.content:
                if isinstance(item, str):
                    return item.strip()
    return None


def _extract_field_int(msg: Message, field_name: str) -> int:
    val = _extract_field_value(msg, field_name)
    if val is None:
        return 0
    return int(val)


def _extract_field_float(msg: Message, field_name: str) -> float:
    val = _extract_field_value(msg, field_name)
    if val is None:
        return 0.0
    return float(val)


def worker_process(
    raw_queue: Queue[bytes | None],
    result_queue: Queue[dict[str, Any] | None],
    worker_id: int,
) -> None:
    """Consume raw XML from *raw_queue*, transform to NMEA, push to *result_queue*."""
    pid = os.getpid()
    log.info("[Worker %d PID=%d] started", worker_id, pid)
    parser = XmlParser()
    processed = 0
    errors = 0

    while True:
        payload = raw_queue.get()
        if payload is _POISON:
            break

        t0 = time.perf_counter_ns()
        try:
            # ① Deserialize XML → xsdata Mavlink dataclass
            mavlink_obj: Mavlink = parser.from_bytes(payload, Mavlink)

            # ② Find the GLOBAL_POSITION_INT message
            if not mavlink_obj.messages or not mavlink_obj.messages.message:
                continue
            msg = mavlink_obj.messages.message[0]

            # ③ Extract fields (degE7 → degrees, cm/s → m/s, cdeg → deg)
            lat_e7 = _extract_field_int(msg, "lat")
            lon_e7 = _extract_field_int(msg, "lon")
            alt_mm = _extract_field_int(msg, "alt")
            vx_cmps = _extract_field_int(msg, "vx")
            vy_cmps = _extract_field_int(msg, "vy")
            hdg_cdeg = _extract_field_int(msg, "hdg")

            lat_deg = lat_e7 / 1e7
            lon_deg = lon_e7 / 1e7
            alt_m = alt_mm / 1000.0
            speed_mps = (vx_cmps**2 + vy_cmps**2) ** 0.5 / 100.0
            heading_deg = hdg_cdeg / 100.0

            utc_now = datetime.now(timezone.utc)

            # ④ Build $GPRMC NMEA sentence
            nmea = build_rmc(
                lat_deg=lat_deg,
                lon_deg=lon_deg,
                speed_mps=speed_mps,
                course_deg=heading_deg,
                utc=utc_now,
            )

            elapsed_us = (time.perf_counter_ns() - t0) // 1_000

            result = PipelineResult(
                timestamp_utc=utc_now.isoformat(),
                mavlink_msg_id=msg.id,
                mavlink_msg_name=msg.name,
                lat_deg=lat_deg,
                lon_deg=lon_deg,
                alt_m=alt_m,
                speed_mps=round(speed_mps, 4),
                heading_deg=round(heading_deg, 2),
                nmea_sentence=nmea.strip(),
                worker_pid=pid,
                processing_time_us=elapsed_us,
            )
            result_queue.put(asdict(result))
            processed += 1

        except Exception:
            errors += 1
            log.exception("[Worker %d] error processing message", worker_id)

    log.info(
        "[Worker %d PID=%d] shutting down - processed=%d errors=%d",
        worker_id,
        pid,
        processed,
        errors,
    )
    result_queue.put(_POISON)


# ────────────────────────────────────────────────────────────────────
# Writer Process — drain result_queue → io.open append to JSONL
# ────────────────────────────────────────────────────────────────────


def writer_process(
    result_queue: Queue[dict[str, Any] | None],
    output_path: str,
    num_workers: int,
) -> None:
    """Consume results and append each as a JSON line to *output_path*."""
    pid = os.getpid()
    log.info("[Writer  PID=%d] output -> %s", pid, output_path)
    written = 0
    poison_count = 0

    # Use io.open for explicit, unbuffered line-append
    with io.open(output_path, "a", encoding="utf-8") as fh:
        while poison_count < num_workers:
            record = result_queue.get()
            if record is _POISON:
                poison_count += 1
                continue

            line = json.dumps(record, separators=(",", ":"))
            fh.write(line + "\n")
            fh.flush()
            written += 1

            if written % 1_000 == 0:
                log.info("[Writer] %d records written", written)

    log.info("[Writer  PID=%d] done - %d total records", pid, written)


# ────────────────────────────────────────────────────────────────────
# Pipeline orchestrator
# ────────────────────────────────────────────────────────────────────


def run_pipeline(
    host: str = "127.0.0.1",
    port: int = 14550,
    num_workers: int | None = None,
    max_messages: int = 10_000,
    output_path: str = "output.jsonl",
) -> None:
    """Launch the full multiprocessing pipeline.

    Parameters
    ----------
    host, port : str, int
        Where the MAVLink XML simulator is listening.
    num_workers : int | None
        Number of XML-parsing worker processes.
        Defaults to ``min(cpu_count, 8)`` when *None*.
    max_messages : int
        How many raw XML messages to consume before shutting down.
    output_path : str
        Path to the ``.jsonl`` output file (append mode).
    """
    if num_workers is None:
        num_workers = min(os.cpu_count() or 4, 8)

    log.info(
        "Pipeline config: workers=%d  max_messages=%d  output=%s",
        num_workers,
        max_messages,
        output_path,
    )

    # Bounded queues to apply back-pressure
    raw_queue: Queue[bytes | None] = Queue(maxsize=num_workers * 256)
    result_queue: Queue[dict[str, Any] | None] = Queue(maxsize=num_workers * 256)

    # Launch writer first (it blocks on an empty queue, harmless)
    writer = Process(
        target=writer_process,
        args=(result_queue, output_path, num_workers),
        name="writer",
        daemon=False,
    )
    writer.start()

    # Launch workers
    workers: list[Process] = []
    for i in range(num_workers):
        w = Process(
            target=worker_process,
            args=(raw_queue, result_queue, i),
            name=f"worker-{i}",
            daemon=False,
        )
        w.start()
        workers.append(w)

    # Launch reader last (it drives the pipeline)
    reader = Process(
        target=reader_process,
        args=(raw_queue, host, port, max_messages, num_workers),
        name="reader",
        daemon=False,
    )
    reader.start()

    # ── Wait for completion ──
    reader.join()
    log.info("Reader finished")

    for w in workers:
        w.join()
    log.info("All workers finished")

    writer.join()
    log.info("Writer finished - pipeline complete")
