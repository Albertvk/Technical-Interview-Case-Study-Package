#!/usr/bin/env python3
"""Concurrent SnapMirror-style replication health report."""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--volumes", required=True, help="CSV with volume_id,source,target")
    parser.add_argument("--lag-red-minutes", type=int, default=60)
    parser.add_argument("--lag-amber-minutes", type=int, default=30)
    parser.add_argument("--output-dir", default="reports")
    return parser.parse_args()


async def precheck_volume(row: dict[str, str], thresholds: tuple[int, int]) -> dict:
    """
    Replace this mock implementation with ONTAP REST / NetApp SDK calls.

    Required data:
      relationship state
      last successful snapshot transfer time
      last transfer attempt time
      lag in minutes
    """
    await asyncio.sleep(0.05)
    amber, red = thresholds
    lag = int(row.get("lag_minutes", "0"))
    state = row.get("state", "idle")
    last_transfer = row.get(
        "last_successful_transfer",
        datetime.now(timezone.utc).isoformat(),
    )

    if state.lower() not in {"idle", "in_sync", "snapmirrored"}:
        status = "RED"
    elif lag >= red:
        status = "RED"
    elif lag >= amber:
        status = "AMBER"
    else:
        status = "GREEN"

    return {
        "volume_id": row["volume_id"],
        "source": row["source"],
        "target": row["target"],
        "relationship_state": state,
        "lag_minutes": lag,
        "last_successful_snapshot_transfer": last_transfer,
        "status": status,
    }


async def run(rows: Iterable[dict[str, str]], thresholds: tuple[int, int]) -> list[dict]:
    semaphore = asyncio.Semaphore(30)

    async def bounded(row: dict[str, str]) -> dict:
        async with semaphore:
            return await precheck_volume(row, thresholds)

    return await asyncio.gather(*(bounded(row) for row in rows))


def main() -> int:
    args = parse_args()
    with open(args.volumes, newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))

    threshold_pair = (args.lag_amber_minutes, args.lag_red_minutes)
    report = asyncio.run(run(rows, threshold_pair))
    counts = {status: sum(r["status"] == status for r in report) for status in ("GREEN", "AMBER", "RED")}
    go_nogo = "NO-GO" if counts["RED"] else ("NO-GO" if counts["AMBER"] else "GO")

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    csv_path = output_dir / f"replication_health_{timestamp}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as destination:
        fieldnames = ["volume_id", "source", "target", "relationship_state", "lag_minutes", "last_successful_snapshot_transfer", "status"]
        writer = csv.DictWriter(destination, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(report)

    json_path = output_dir / f"replication_health_{timestamp}.json"
    summary = {
        "decision": go_nogo,
        "counts": counts,
        "thresholds": {
            "amber_lag_minutes": args.lag_amber_minutes,
            "red_lag_minutes": args.lag_red_minutes,
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "volumes": report,
    }
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(json.dumps({"decision": go_nogo, "counts": counts, "csv": str(csv_path), "json": str(json_path)}, indent=2))
    return 0 if go_nogo == "GO" else 1


if __name__ == "__main__":
    raise SystemExit(main())
