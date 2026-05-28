"""Convert Tushare daily CSV (qlib_ready format) -> Qlib binary format.

Produces a complete Qlib data directory under qlib_data/tushare_data/
with calendars, instruments, and per-stock per-field .day.bin files.

Usage (standalone):
    python scripts/convert_tushare_to_qlib.py
"""

from __future__ import annotations

import csv
import gc
import re
import shutil
import sys
from pathlib import Path

# Add parent directory to sys.path so `factor_store` can be imported
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import tqdm

# Tushare CSV stores dates as YYYYMMDD, Qlib calendar uses YYYY-MM-DD
_DATE_TUSHARE_RE = re.compile(r"^\d{8}$")


def _to_qlib_date(d: str) -> str:
    """Convert YYYYMMDD -> YYYY-MM-DD; pass through if already Qlib format."""
    if _DATE_TUSHARE_RE.match(d):
        return f"{d[:4]}-{d[4:6]}-{d[6:8]}"
    return d

# ---------------------------------------------------------------------------
# Qlib fields to produce from Tushare-normalised CSV
# ---------------------------------------------------------------------------
# Tushare CSV columns: symbol, date, open, high, low, close, volume, money, factor
#
# Community data also has: adjclose, amount, change, dividends, splits, vwap
# We produce the ones derivable from our columns.

SOURCE_FIELD_MAP: dict[str, str] = {
    "open": "open",
    "high": "high",
    "low": "low",
    "close": "close",
    "volume": "volume",
    "amount": "money",  # Tushare calls it "money", Qlib calls it "amount"
    "money": "money",  # keep both for expression compatibility
    "factor": "factor",
}

# Derived fields
DERIVED_FIELDS: dict[str, tuple[str, ...]] = {
    "adjclose": ("close", "factor"),  # adjclose = close * factor
}


def normalize_volume_units(df: pd.DataFrame) -> pd.DataFrame:
    """Convert Tushare lot volume to shares when needed.

    Tushare `vol` is usually in hands/lots while Qlib exchange impact cost
    expects share volume.  Some cached files may already be corrected, so infer
    the unit from the relationship between volume, close, and Tushare `amount`
    (thousand yuan).
    """
    required = {"volume", "close", "money"}
    if not required.issubset(df.columns):
        return df
    volume = pd.to_numeric(df["volume"], errors="coerce")
    close = pd.to_numeric(df["close"], errors="coerce")
    money = pd.to_numeric(df["money"], errors="coerce")
    ratio = (volume * close / (money * 1000)).replace([np.inf, -np.inf], np.nan).dropna()
    ratio = ratio[ratio > 0]
    if not ratio.empty and ratio.median() < 0.2:
        df = df.copy()
        df["volume"] = volume * 100
    return df


def _to_float(value: object) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def _median(values: list[float]) -> float:
    if not values:
        return float("nan")
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def read_symbol_rows(csv_path: Path, calendar_index: dict[str, int]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    ratios: list[float] = []
    with csv_path.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for raw in reader:
            date = _to_qlib_date(str(raw.get("date", "")))
            date_idx = calendar_index.get(date)
            if date_idx is None:
                continue

            row: dict[str, object] = dict(raw)
            row["date"] = date
            row["date_idx"] = date_idx
            volume = _to_float(row.get("volume"))
            close = _to_float(row.get("close"))
            money = _to_float(row.get("money"))
            if volume > 0 and close > 0 and money > 0 and len(ratios) < 200:
                ratios.append(volume * close / (money * 1000))
            rows.append(row)

    if rows and ratios and _median(ratios) < 0.2:
        for row in rows:
            volume = _to_float(row.get("volume"))
            row["volume"] = volume * 100 if not np.isnan(volume) else ""

    rows.sort(key=lambda row: int(row["date_idx"]))
    return rows


def align_row_values(rows: list[dict[str, object]], field: str) -> tuple[int, list[float]]:
    if not rows or field not in rows[0]:
        return 0, []
    date_to_value = {int(row["date_idx"]): _to_float(row.get(field)) for row in rows}
    first_idx = min(date_to_value)
    last_idx = max(date_to_value)
    return first_idx, [date_to_value.get(idx, float("nan")) for idx in range(first_idx, last_idx + 1)]


def read_calendar(path: Path) -> list[str]:
    """Load day.txt as list of date strings."""
    with open(path, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def align_values(
    df: pd.DataFrame,
    calendar_index: dict[str, int],
    calendar: list[str],
    field: str,
) -> tuple[int, list[float]]:
    """Build a dense float32 array aligned to the calendar.

    Returns:
        (start_index, list_of_values) where list_of_values covers
        one entry per calendar day from the stock's first to last date.
    """
    # Build lookup: date_idx -> float value
    if field not in df.columns:
        return 0, []

    date_to_idx = dict(zip(df["date_idx"], pd.to_numeric(df[field], errors="coerce")))

    first_idx = df["date_idx"].min()
    last_idx = df["date_idx"].max()

    values: list[float] = []
    for idx in range(first_idx, last_idx + 1):
        v = date_to_idx.get(idx)
        if v is not None and not (isinstance(v, float) and np.isnan(v)):
            values.append(float(v))
        else:
            values.append(float("nan"))

    return int(first_idx), values


def compute_adjclose(
    close_vals: list[float], factor_vals: list[float]
) -> list[float]:
    """adjclose = close * factor, NaN if either is NaN."""
    result: list[float] = []
    for c, f in zip(close_vals, factor_vals):
        if np.isnan(c) or np.isnan(f):
            result.append(float("nan"))
        else:
            result.append(c * f)
    return result


def write_bin_file(path: Path, start_index: int, values: list[float]) -> None:
    """Write a single .day.bin file."""
    arr = np.empty(len(values) + 1, dtype=np.float32)
    arr[0] = float(start_index)
    for i, v in enumerate(values):
        arr[i + 1] = float(v) if not np.isnan(v) else float("nan")
    path.parent.mkdir(parents=True, exist_ok=True)
    arr.tofile(path)


def convert(
    tushare_ready_dir: Path,
    qlib_data_dir: Path,
    ref_data_dir: Path,
) -> int:
    """Convert Tushare CSV files to Qlib binary format.

    Args:
        tushare_ready_dir: Directory with <symbol>.csv files from Tushare ingestion
                          (e.g. data/qlib_ready/a_share/daily/).
        qlib_data_dir: Output Qlib data directory
                       (e.g. ../qlib_data/tushare_data/).
        ref_data_dir: Reference Qlib data directory with community data
                     (e.g. ../qlib_data/cn_data/).
                     Calendar and day_future copied from here.

    Returns:
        Number of symbols processed.
    """
    # ------------------------------------------------------------------
    # Setup output structure
    # ------------------------------------------------------------------
    cal_dir = qlib_data_dir / "calendars"
    cal_dir.mkdir(parents=True, exist_ok=True)

    feat_dir = qlib_data_dir / "features"
    feat_dir.mkdir(parents=True, exist_ok=True)

    instr_dir = qlib_data_dir / "instruments"
    instr_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Copy calendar files from reference data
    # ------------------------------------------------------------------
    ref_cal_dir = ref_data_dir / "calendars"
    for cal_file in ("day.txt", "day_future.txt"):
        src = ref_cal_dir / cal_file
        if src.exists():
            shutil.copy2(src, cal_dir / cal_file)
            print(f"[CONVERT] Calendar: copied {cal_file} from reference")

    # Load calendar
    calendar_path = cal_dir / "day.txt"
    calendar = read_calendar(calendar_path)
    if not calendar:
        print("[CONVERT] ERROR: calendar is empty!")
        return 0

    calendar_index = {d: i for i, d in enumerate(calendar)}
    print(f"[CONVERT] Calendar loaded: {len(calendar)} dates "
          f"({calendar[0]} .. {calendar[-1]})")

    # ------------------------------------------------------------------
    # Process each CSV
    # ------------------------------------------------------------------
    csv_files = sorted(tushare_ready_dir.glob("*.csv"))
    if not csv_files:
        print(f"[CONVERT] No CSV files found in {tushare_ready_dir}")
        return 0

    symbol_count = 0
    stock_records: list[list[str, str, str]] = []  # symbol, start_date, end_date
    main_board_stock_records: list[list[str, str, str]] = []

    from factor_store.main_board_universe import is_main_board_stock

    for index, csv_path in enumerate(csv_files, start=1):
        symbol = csv_path.stem
        rows = read_symbol_rows(csv_path, calendar_index)
        if not rows:
            continue

        first_date = str(rows[0]["date"])
        last_date = str(rows[-1]["date"])
        stock_records.append([symbol, first_date, last_date])

        # Check if main-board
        if is_main_board_stock(symbol):
            main_board_stock_records.append([symbol, first_date, last_date])

        # Build aligned values for each field
        field_values: dict[str, tuple[int, list[float]]] = {}
        for field, src_col in SOURCE_FIELD_MAP.items():
            if src_col not in rows[0]:
                tqdm.tqdm.write(f"  [SKIP] {symbol}: {src_col} not in CSV columns")
                continue
            idx, vals = align_row_values(rows, src_col)
            if vals:
                field_values[field] = (idx, vals)

        # Compute derived fields
        if "close" in field_values and "factor" in field_values:
            _, close_vals = field_values["close"]
            _, factor_vals = field_values["factor"]
            adjclose_vals = compute_adjclose(close_vals, factor_vals)
            field_values["adjclose"] = (field_values["close"][0], adjclose_vals)

        # Write bin files
        symbol_dir = feat_dir / symbol
        for field, (start_idx, vals) in field_values.items():
            bin_path = symbol_dir / f"{field}.day.bin"
            write_bin_file(bin_path, start_idx, vals)

        symbol_count += 1
        if index % 1000 == 0:
            print(f"[CONVERT] processed {index}/{len(csv_files)} files")
            gc.collect()

    print(f"[CONVERT] {symbol_count} symbols written to {qlib_data_dir / 'features'}")

    # ------------------------------------------------------------------
    # Write instrument files
    # ------------------------------------------------------------------
    _write_instrument(instr_dir / "all.txt", stock_records)
    print(f"[CONVERT] instruments/all.txt: {len(stock_records)} stocks")

    _write_instrument(instr_dir / "main_board.txt", main_board_stock_records)
    print(f"[CONVERT] instruments/main_board.txt: "
          f"{len(main_board_stock_records)} stocks")

    return symbol_count


def _write_instrument(path: Path, records: list[list[str, str, str]]) -> None:
    """Write a Qlib instrument file in tab-separated format.

    Format: SYMBOL\tSTART_DATE\tEND_DATE  (no header)
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for symbol, start, end in sorted(records, key=lambda x: x[0]):
            f.write(f"{symbol}\t{start}\t{end}\n")


def main() -> int:
    ROOT = Path(__file__).resolve().parents[1]
    TUSHARE_READY = ROOT / "data" / "qlib_ready" / "a_share" / "daily"
    QLIB_DATA = ROOT.parent / "qlib_data" / "tushare_data"
    REF_DATA = ROOT.parent / "qlib_data" / "cn_data"

    print(f"[CONVERT] Tushare ready: {TUSHARE_READY}")
    print(f"[CONVERT] Qlib output:   {QLIB_DATA}")
    print(f"[CONVERT] Reference:     {REF_DATA}")

    if not TUSHARE_READY.exists():
        print(f"[CONVERT] ERROR: {TUSHARE_READY} does not exist. "
              f"Run Tushare ingestion first.")
        return 1

    if not REF_DATA.exists():
        print(f"[CONVERT] ERROR: {REF_DATA} does not exist. "
              f"Need community binary data as reference for calendar.")
        return 1

    n = convert(TUSHARE_READY, QLIB_DATA, REF_DATA)
    if n:
        print(f"[CONVERT] Done. {n} symbols converted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
