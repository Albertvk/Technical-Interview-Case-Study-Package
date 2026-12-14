#!/usr/bin/env python3
"""Simple FSx and S3 tiered-cost model."""

import argparse
import json


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--total-tb", type=float, default=400)
    parser.add_argument("--hot-percent", type=float, default=10)
    parser.add_argument("--warm-percent", type=float, default=30)
    parser.add_argument("--cold-percent", type=float, default=60)
    parser.add_argument("--ssd-per-gb-month", type=float, default=0.23)
    parser.add_argument("--capacity-per-gb-month", type=float, default=0.025)
    parser.add_argument("--archive-per-gb-month", type=float, default=0.001)
    args = parser.parse_args()

    percentages = args.hot_percent + args.warm_percent + args.cold_percent
    if abs(percentages - 100) > 0.001:
        parser.error("hot + warm + cold percentages must equal 100")

    # Decimal TB for the executive estimate. Update to TiB if AWS volume sizing requires it.
    total_gb = args.total_tb * 1000
    hot_gb = total_gb * args.hot_percent / 100
    warm_gb = total_gb * args.warm_percent / 100
    cold_gb = total_gb * args.cold_percent / 100

    lift_shift = total_gb * args.ssd_per_gb_month
    tiered = (
        hot_gb * args.ssd_per_gb_month
        + warm_gb * args.capacity_per_gb_month
        + cold_gb * args.archive_per_gb_month
    )

    print(json.dumps({
        "assumption": "Decimal TB, before throughput, backup, transfer, restore, and tax",
        "logical_gb": total_gb,
        "class_gb": {"hot": hot_gb, "warm": warm_gb, "cold": cold_gb},
        "lift_shift_monthly_usd": round(lift_shift, 2),
        "tiered_monthly_usd": round(tiered, 2),
        "monthly_savings_usd": round(lift_shift - tiered, 2),
        "savings_percent": round((lift_shift - tiered) / lift_shift * 100, 2),
    }, indent=2))


if __name__ == "__main__":
    main()
