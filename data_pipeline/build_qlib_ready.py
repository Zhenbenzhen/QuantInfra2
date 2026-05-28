from __future__ import annotations

from pathlib import Path

import pandas as pd

from .provider_registry import default_provider_paths
from .tushare_storage import read_table, write_table


def build_qlib_ready_daily(project_root: Path | None = None) -> Path:
    root = (project_root or default_provider_paths().project_root).resolve()
    source = root / "data" / "normalized" / "tushare" / "daily.csv"
    target = root / "data" / "qlib_ready" / "tushare" / "daily.csv"
    df = read_table(source)
    if df.empty:
        raise RuntimeError("No normalized Tushare data found. Run incremental ingestion first.")
    qlib_ready = df[["symbol", "date", "open", "high", "low", "close", "volume", "money", "factor"]].copy()
    qlib_ready = qlib_ready.sort_values(["symbol", "date"]).reset_index(drop=True)
    write_table(qlib_ready, target)
    return target
