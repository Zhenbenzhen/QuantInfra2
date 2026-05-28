"""Add $vwap field to Qlib binary data, computed as money / volume."""
import numpy as np
from pathlib import Path
import sys

FEATURES_DIR = Path(r"D:\OpenCodeProjects\Qlib\qlib_data\tushare_data\features")


def read_bin_field(stock_dir: Path, field: str) -> np.ndarray | None:
    """Read a .day.bin file, returns full array (start_index + values)."""
    path = stock_dir / f"{field}.day.bin"
    if not path.exists():
        print(f"  SKIP: {stock_dir.name} missing {field}.day.bin")
        return None
    return np.fromfile(path, dtype=np.float32)


def write_bin_file(path: Path, start_index: int, values: np.ndarray) -> None:
    """Write values as Qlib .day.bin format."""
    arr = np.empty(len(values) + 1, dtype=np.float32)
    arr[0] = float(start_index)
    arr[1:] = values.astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    arr.tofile(path)


def main():
    stock_dirs = sorted([
        d for d in FEATURES_DIR.iterdir()
        if d.is_dir() and len(d.name) == 8  # SH600000, SZ000001 format
    ])
    print(f"Found {len(stock_dirs)} stock directories")

    computed = 0
    skipped = 0
    errors = 0

    for stock_dir in stock_dirs:
        try:
            money = read_bin_field(stock_dir, "money")
            volume = read_bin_field(stock_dir, "volume")
            close = read_bin_field(stock_dir, "close")

            if money is None or volume is None or close is None:
                skipped += 1
                continue

            # Compute consistent length across all fields
            data_len = min(len(money), len(volume), len(close))

            if not (len(money) == len(volume) == len(close)):
                print(f"  WARN: {stock_dir.name} inconsistent field lengths "
                      f"(money={len(money)}, volume={len(volume)}, close={len(close)})")
                # Align to shortest
                money = money[:data_len]
                volume = volume[:data_len]
                close = close[:data_len]

            start_index = int(money[0])
            m_values = money[1:]
            v_values = volume[1:]
            c_values = close[1:]

            # Compute vwap = money / volume
            # Avoid division by zero: where volume > 0, vwap = money / volume; else NaN
            vwap = np.divide(m_values, v_values, where=v_values > 0,
                             out=np.full_like(m_values, np.nan, dtype=np.float32))

            # Clip extreme values (potential data errors where volume is tiny)
            # If vwap > 100x close, treat as NaN (data quality issue)
            extreme_mask = (vwap > c_values * 100) | (vwap < c_values * 0.01)
            extreme_mask &= (c_values > 0)
            if np.any(extreme_mask):
                vwap[extreme_mask] = np.nan

            out_path = stock_dir / "vwap.day.bin"
            write_bin_file(out_path, start_index, vwap)
            computed += 1

            if computed % 500 == 0:
                print(f"  Progress: {computed}/{len(stock_dirs)}")

        except Exception as e:
            print(f"  ERROR: {stock_dir.name}: {e}")
            errors += 1

    print(f"\nDone: {computed} stocks with $vwap written, {skipped} skipped (missing data), {errors} errors")


if __name__ == "__main__":
    main()
