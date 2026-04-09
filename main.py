"""MAVLink XML → NMEA GPRMC Multiprocessing Pipeline.

Usage
-----
::

    # Run both the TCP simulator and the processing pipeline:
    uv run python main.py

    # Or run them separately in two terminals:
    uv run python main.py --mode simulator
    uv run python main.py --mode pipeline

    # Custom knobs:
    uv run python main.py --workers 6 --messages 50000 --rate 100 --port 14550
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import multiprocessing as mp
import os
import threading
import time
import json

from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table
from rich.panel import Panel

# Use a global console for rich
console = Console()


def setup_logging() -> None:
    """Setup colorful rich logging."""
    # Remove all handlers from root logger
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)

    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(console=console, rich_tracebacks=True, markup=True)],
    )


setup_logging()
log = logging.getLogger(__name__)


def _run_simulator_thread(host: str, port: int, rate_hz: float) -> None:
    """Run the async TCP simulator in a background thread."""
    from src.simulator import run_simulator

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(run_simulator(host=host, port=port, rate_hz=rate_hz))
    except asyncio.CancelledError:
        pass
    finally:
        loop.close()


def _print_summary(output_path: str, elapsed: float, max_messages: int) -> None:
    """Print a rich summary table after the pipeline completes."""
    if not os.path.exists(output_path):
        console.print(f"[bold red]Output file not found:[/] {output_path}")
        return

    with open(output_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    total = len(lines)
    if total == 0:
        console.print("[bold yellow]Output file is empty[/]")
        return

    # Parse a sample for stats
    processing_times: list[int] = []
    worker_pids: set[int] = set()
    for line in lines:
        try:
            rec = json.loads(line)
            processing_times.append(rec["processing_time_us"])
            worker_pids.add(rec["worker_pid"])
        except json.JSONDecodeError:
            pass

    if not processing_times:
        console.print("[bold red]Could not parse any valid JSON lines[/]")
        return

    avg_us = sum(processing_times) / len(processing_times)
    min_us = min(processing_times)
    max_us = max(processing_times)
    
    # Calculate throughput based strictly on messages processed this run
    # (since the output file itself holds historically appended records)
    throughput = max_messages / elapsed if elapsed > 0 else 0

    first_rec = json.loads(lines[0])
    last_rec = json.loads(lines[-1])

    # Build rich table
    table = Table(title="Pipeline Summary", show_header=False, box=None)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Output file", output_path)
    table.add_row("Total records", f"{total:,}")
    table.add_row("Elapsed time", f"{elapsed:.2f}s")
    table.add_row("Throughput", f"{throughput:,.0f} msg/s")
    table.add_row(
        "Worker processes", f"{len(worker_pids)} (PIDs: {sorted(worker_pids)})"
    )

    table.add_row("", "")
    table.add_row("[b]Processing Time[/b]", "")
    table.add_row("  Average", f"{avg_us:,.0f} µs")
    table.add_row("  Fastest", f"{min_us:,} µs")
    table.add_row("  Slowest", f"{max_us:,} µs")

    console.print()
    console.print(
        Panel(
            table,
            title="✅ [bold green]PIPELINE COMPLETE",
            border_style="green",
            expand=False,
        )
    )

    console.print(
        f"[bright_black]First NMEA:[/bright_black] [bold yellow]{first_rec['nmea_sentence']}[/]"
    )
    console.print(
        f"[bright_black]Last  NMEA:[/bright_black] [bold yellow]{last_rec['nmea_sentence']}[/]"
    )
    console.print()


def main() -> None:
    # On Windows the "spawn" start method is the default and required.
    if mp.get_start_method(allow_none=True) is None:
        mp.set_start_method("spawn")

    parser = argparse.ArgumentParser(
        description="MAVLink XML → NMEA GPRMC multiprocessing pipeline demo",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--mode",
        choices=["both", "simulator", "pipeline"],
        default="both",
        help="Run the simulator, pipeline, or both (default: both)",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind / connect host")
    parser.add_argument(
        "--port", type=int, default=14550, help="TCP port (default: 14550)"
    )
    parser.add_argument(
        "--rate", type=float, default=50.0, help="Simulator msg/s (default: 50)"
    )
    parser.add_argument(
        "--workers", type=int, default=None, help="Worker processes (default: auto)"
    )
    parser.add_argument(
        "--messages",
        type=int,
        default=10_000,
        help="Messages to process (default: 10,000)",
    )
    parser.add_argument("--output", default="output.jsonl", help="JSONL output path")

    args = parser.parse_args()

    if args.mode == "simulator":
        from src.simulator import run_simulator

        asyncio.run(run_simulator(host=args.host, port=args.port, rate_hz=args.rate))
        return

    if args.mode in ("both", "pipeline"):
        if args.mode == "both":
            # Start the simulator in a daemon thread
            sim_thread = threading.Thread(
                target=_run_simulator_thread,
                args=(args.host, args.port, args.rate),
                daemon=True,
                name="simulator",
            )
            sim_thread.start()
            log.info("Simulator thread started - waiting 1s for it to bind ...")
            time.sleep(1.0)

        from src.pipeline import run_pipeline

        t_start = time.perf_counter()
        run_pipeline(
            host=args.host,
            port=args.port,
            num_workers=args.workers,
            max_messages=args.messages,
            output_path=args.output,
        )
        elapsed = time.perf_counter() - t_start

        _print_summary(args.output, elapsed, args.messages)


if __name__ == "__main__":
    main()
