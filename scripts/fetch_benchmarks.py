"""
Fetch real benchmark index data from Tushare for the dashboard.

Output: reports/artifacts/benchmark_data.json

Usage:
    python scripts/fetch_benchmarks.py
"""

import io
import json
import os
import sys
from pathlib import Path

import tushare as ts

# Force UTF-8 for console output (handles Chinese characters)
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


# ── Benchmarks matching the dashboard BENCHMARKS array ──────────
BENCHMARKS = [
    {"label": "沪深300",  "code": "000300.SH"},
    {"label": "中证500",  "code": "000905.SH"},
    {"label": "创业板指",  "code": "399006.SZ"},
    {"label": "上证指数",  "code": "000001.SH"},
    {"label": "中证1000", "code": "000852.SH"},
    {"label": "中证全指",  "code": "000985.SH"},
    {"label": "科创50",   "code": "000688.SH"},
    {"label": "上证50",   "code": "000016.SH"},
    {"label": "中证800",  "code": "000906.SH"},
    {"label": "深证成指",  "code": "399001.SZ"},
    {"label": "科创100",  "code": "000698.SH"},
]

# Adjust date range as needed — covering ~5 years gives good overlap
START_DATE = "20200101"
END_DATE = "20260522"

# Where to save
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "reports" / "artifacts"
OUTPUT_FILE = OUTPUT_DIR / "benchmark_data.json"


def init_tushare():
    """Initialise Tushare pro API, trying .env then default token."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    token = None
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("TUSHARE_TOKEN="):
                token = line.split("=", 1)[1].strip()
                break
    if not token:
        token = "0450047eddbcb4e79eb8799cfa38e7187c37818c43b7d498436f2d79"
    ts.set_token(token)
    return ts.pro_api()


def fetch_index(pro, ts_code: str, label: str) -> list[dict] | None:
    """Fetch daily data for one index, return list of {date, return, close}."""
    print(f"  Fetching {label} ({ts_code}) ...", end=" ", flush=True)
    try:
        df = pro.index_daily(
            ts_code=ts_code,
            start_date=START_DATE,
            end_date=END_DATE,
            fields="trade_date,close,pct_chg",
        )
    except Exception as exc:
        print(f"ERROR: {exc}")
        return None

    if df is None or df.empty:
        print("no data")
        return None

    # Sort ascending by date
    df = df.sort_values("trade_date").reset_index(drop=True)
    rows = []
    for _, row in df.iterrows():
        date_str = str(row["trade_date"])
        # Normalise to YYYY-MM-DD
        if len(date_str) == 8:
            date_str = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"
        pct = float(row["pct_chg"]) if row["pct_chg"] is not None else 0.0
        close = float(row["close"]) if row["close"] is not None else 0.0
        rows.append({
            "date": date_str,
            "return": round(pct / 100.0, 8),  # decimal form
            "close": round(close, 4),
        })

    print(f"{len(rows)} days")
    return rows


def main():
    pro = init_tushare()
    result = {}

    print(f"Fetching {len(BENCHMARKS)} indices from Tushare ...")
    for bm in BENCHMARKS:
        data = fetch_index(pro, bm["code"], bm["label"])
        if data is not None:
            result[bm["code"]] = data

    # Ensure output directory exists
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    print(f"\nDone — {len(result)} indices saved to {OUTPUT_FILE}")
    print(f"Indices saved: {[bm['label'] for bm in BENCHMARKS if bm['code'] in result]}")
    if len(result) < len(BENCHMARKS):
        failed = [bm["label"] for bm in BENCHMARKS if bm["code"] not in result]
        print(f"Failed: {failed}")


if __name__ == "__main__":
    main()
