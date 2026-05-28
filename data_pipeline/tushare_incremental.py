from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from .demo_data import generate_demo_daily
from .provider_registry import default_provider_paths
from .tushare_client import TushareHttpClient
from .tushare_schema import DAILY_KEY_COLUMNS, tushare_to_qlib_symbol
from .tushare_storage import load_state, read_table, save_state, upsert_rows, write_table


@dataclass(frozen=True)
class IncrementalResult:
    raw_path: Path
    normalized_path: Path
    state_path: Path
    rows: int
    start: str
    end: str
    mode: str

    def as_dict(self) -> dict[str, object]:
        return {
            "raw_path": str(self.raw_path),
            "normalized_path": str(self.normalized_path),
            "state_path": str(self.state_path),
            "rows": self.rows,
            "start": self.start,
            "end": self.end,
            "mode": self.mode,
        }


def _compact_date(date_text: str) -> str:
    return date_text.replace("-", "")


def _pretty_date(date_text: str) -> str:
    return f"{date_text[:4]}-{date_text[4:6]}-{date_text[6:8]}"


def _with_overlap(start: str, state: dict[str, object], overlap_days: int) -> str:
    last_end = str(state.get("last_end", ""))
    if not last_end:
        return start
    last_start = str(state.get("last_start", ""))
    overlap_start = datetime.strptime(last_end, "%Y%m%d") - timedelta(days=overlap_days)
    requested = datetime.strptime(start, "%Y%m%d")
    if last_start and requested < datetime.strptime(last_start, "%Y%m%d"):
        return start
    return datetime.strftime(overlap_start, "%Y%m%d")


def fetch_live_daily(start: str, end: str, client: TushareHttpClient | None = None) -> pd.DataFrame:
    api = client or TushareHttpClient.from_env()
    rows: list[dict[str, object]] = []
    for date in pd.date_range(_pretty_date(start), _pretty_date(end), freq="D"):
        trade_date = datetime.strftime(date, "%Y%m%d")
        rows.extend(
            api.query(
                "daily",
                params={"trade_date": trade_date},
                fields=["ts_code", "trade_date", "open", "high", "low", "close", "vol", "amount"],
                retries=3,
                sleep_seconds=0.8,
            )
        )
    return pd.DataFrame(rows)


def normalize_daily(raw: pd.DataFrame) -> pd.DataFrame:
    if raw.empty:
        return pd.DataFrame(
            columns=["symbol", "date", "open", "high", "low", "close", "volume", "money", "factor", "source_ts_code"]
        )
    df = raw.copy()
    df["trade_date"] = df["trade_date"].astype(str)
    df["symbol"] = df["ts_code"].map(tushare_to_qlib_symbol)
    df["date"] = df["trade_date"].map(_pretty_date)
    df["volume"] = pd.to_numeric(df["vol"], errors="coerce") * 100
    df["money"] = pd.to_numeric(df["amount"], errors="coerce")
    df["factor"] = 1.0
    df["source_ts_code"] = df["ts_code"]
    for column in ["open", "high", "low", "close"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    columns = ["symbol", "date", "open", "high", "low", "close", "volume", "money", "factor", "source_ts_code"]
    return df[columns].sort_values(["symbol", "date"]).reset_index(drop=True)


def run_incremental_daily(
    start: str = "2025-01-01",
    end: str = "2026-05-20",
    mode: str = "cached",
    project_root: Path | None = None,
    overlap_days: int = 10,
) -> IncrementalResult:
    root = (project_root or default_provider_paths().project_root).resolve()
    raw_path = root / "data" / "raw" / "tushare" / "daily.csv"
    normalized_path = root / "data" / "normalized" / "tushare" / "daily.csv"
    state_path = root / "data" / "raw" / "tushare" / "state.json"
    state = load_state(state_path)
    start_compact = _compact_date(start)
    end_compact = _compact_date(end)
    fetch_start = _with_overlap(start_compact, state, overlap_days) if mode in {"live", "demo"} else start_compact

    existing = read_table(raw_path)
    if mode == "live":
        incoming = fetch_live_daily(fetch_start, end_compact)
    elif mode == "demo":
        incoming = generate_demo_daily(_pretty_date(fetch_start), _pretty_date(end_compact))
    elif mode == "cached":
        incoming = pd.DataFrame(columns=existing.columns if not existing.empty else DAILY_KEY_COLUMNS)
    else:
        raise ValueError("mode must be one of: live, cached, demo")

    raw = upsert_rows(existing, incoming, DAILY_KEY_COLUMNS)
    if raw.empty and mode == "cached":
        raise RuntimeError("No cached data found. Run with --mode demo or --mode live first.")
    write_table(raw, raw_path)
    normalized = normalize_daily(raw)
    write_table(normalized, normalized_path)
    save_state(
        {
            "last_start": start_compact,
            "last_end": end_compact,
            "last_fetch_start": fetch_start,
            "mode": mode,
            "rows": int(len(raw)),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        },
        state_path,
    )
    return IncrementalResult(raw_path, normalized_path, state_path, int(len(raw)), start, end, mode)
