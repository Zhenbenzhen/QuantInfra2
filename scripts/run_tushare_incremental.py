from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from data_pipeline import build_qlib_ready_daily, run_incremental_daily


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Incrementally fetch/cache Tushare daily A-share data.")
    parser.add_argument("--mode", choices=["live", "cached", "demo"], default="cached")
    parser.add_argument("--start", default="2025-01-01")
    parser.add_argument("--end", default="2026-05-20")
    parser.add_argument("--overlap-days", type=int, default=10)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = run_incremental_daily(args.start, args.end, args.mode, ROOT, args.overlap_days)
    qlib_ready_path = build_qlib_ready_daily(ROOT)
    payload = result.as_dict() | {"qlib_ready_path": str(qlib_ready_path)}
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
