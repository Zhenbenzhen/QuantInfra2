from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from data_pipeline.tushare_ingest import ingest_a_share_daily


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Incrementally ingest A-share daily data from Tushare.")
    parser.add_argument("--start-date", default="2025-01-01")
    parser.add_argument("--end-date", default="2026-05-20")
    parser.add_argument("--sample", action="store_true", help="Use built-in sample rows instead of Tushare.")
    parser.add_argument("--dry-run", action="store_true", help="Show what would happen without writing data.")
    parser.add_argument("--sleep-seconds", type=float, default=0.5)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = ingest_a_share_daily(
        root=ROOT,
        start_date=args.start_date,
        end_date=args.end_date,
        sample=args.sample,
        dry_run=args.dry_run,
        sleep_seconds=args.sleep_seconds,
    )
    print(json.dumps(summary.as_dict(), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
