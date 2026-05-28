from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable

import tqdm

from .incremental_store import append_deduplicate_csv, atomic_write_csv, read_checkpoint, write_checkpoint
from .ingest_stub import tushare_to_qlib_symbol
from .tushare_client import TushareHttpClient, build_tushare_settings

DATE_FMT = "%Y%m%d"

DAILY_FIELDS = [
    "ts_code",
    "trade_date",
    "open",
    "high",
    "low",
    "close",
    "pre_close",
    "change",
    "pct_chg",
    "vol",
    "amount",
]
ADJ_FACTOR_FIELDS = ["ts_code", "trade_date", "adj_factor"]
DAILY_BASIC_FIELDS = [
    "ts_code",
    "trade_date",
    "turnover_rate",
    "turnover_rate_f",
    "volume_ratio",
    "pe",
    "pe_ttm",
    "pb",
    "ps",
    "ps_ttm",
    "total_mv",
    "circ_mv",
]
NORMALIZED_FIELDS = [
    "ts_code",
    "symbol",
    "date",
    "open",
    "high",
    "low",
    "close",
    "pre_close",
    "change",
    "pct_chg",
    "volume",
    "money",
    "factor",
    "turnover_rate",
    "pe_ttm",
    "pb",
    "total_mv",
]
QLIB_READY_FIELDS = ["symbol", "date", "open", "high", "low", "close", "volume", "money", "factor"]


@dataclass(frozen=True)
class IngestSummary:
    mode: str
    start_date: str
    end_date: str
    fetched_trade_dates: int
    normalized_rows: int
    qlib_ready_files: int
    checkpoint_path: str
    message: str

    def as_dict(self) -> dict[str, object]:
        return self.__dict__.copy()


def parse_date(value: str) -> datetime:
    compact = value.replace("-", "")
    return datetime.strptime(compact, DATE_FMT)


def format_date(value: datetime) -> str:
    return value.strftime(DATE_FMT)


def date_range(start_date: str, end_date: str) -> list[str]:
    current = parse_date(start_date)
    end = parse_date(end_date)
    dates: list[str] = []
    while current <= end:
        dates.append(format_date(current))
        current += timedelta(days=1)
    return dates


def sample_daily_rows() -> list[dict[str, object]]:
    return [
        {
            "ts_code": "600000.SH",
            "trade_date": "20250102",
            "open": "8.20",
            "high": "8.36",
            "low": "8.15",
            "close": "8.31",
            "pre_close": "8.10",
            "change": "0.21",
            "pct_chg": "2.59",
            "vol": "1234567",
            "amount": "10259234",
        },
        {
            "ts_code": "600000.SH",
            "trade_date": "20250103",
            "open": "8.31",
            "high": "8.42",
            "low": "8.22",
            "close": "8.28",
            "pre_close": "8.31",
            "change": "-0.03",
            "pct_chg": "-0.36",
            "vol": "1134567",
            "amount": "9423456",
        },
        {
            "ts_code": "000001.SZ",
            "trade_date": "20250102",
            "open": "10.20",
            "high": "10.50",
            "low": "10.10",
            "close": "10.44",
            "pre_close": "10.00",
            "change": "0.44",
            "pct_chg": "4.40",
            "vol": "2234567",
            "amount": "23259234",
        },
        {
            "ts_code": "000001.SZ",
            "trade_date": "20250103",
            "open": "10.44",
            "high": "10.66",
            "low": "10.20",
            "close": "10.30",
            "pre_close": "10.44",
            "change": "-0.14",
            "pct_chg": "-1.34",
            "vol": "2134567",
            "amount": "21999999",
        },
    ]


def sample_adj_factor_rows() -> list[dict[str, object]]:
    return [
        {"ts_code": row["ts_code"], "trade_date": row["trade_date"], "adj_factor": "1.0"}
        for row in sample_daily_rows()
    ]


def sample_daily_basic_rows() -> list[dict[str, object]]:
    return [
        {
            "ts_code": row["ts_code"],
            "trade_date": row["trade_date"],
            "turnover_rate": "1.2",
            "turnover_rate_f": "1.5",
            "volume_ratio": "1.0",
            "pe": "8.5",
            "pe_ttm": "9.1",
            "pb": "0.8",
            "ps": "1.1",
            "ps_ttm": "1.0",
            "total_mv": "1000000",
            "circ_mv": "800000",
        }
        for row in sample_daily_rows()
    ]


def normalize_daily_rows(
    daily_rows: Iterable[dict[str, object]],
    adj_rows: Iterable[dict[str, object]] = (),
    basic_rows: Iterable[dict[str, object]] = (),
) -> list[dict[str, object]]:
    adj_map = {(str(row.get("ts_code")), str(row.get("trade_date"))): row for row in adj_rows}
    basic_map = {(str(row.get("ts_code")), str(row.get("trade_date"))): row for row in basic_rows}
    normalized: list[dict[str, object]] = []
    for row in daily_rows:
        ts_code = str(row.get("ts_code", ""))
        trade_date = str(row.get("trade_date", ""))
        key = (ts_code, trade_date)
        adj = adj_map.get(key, {})
        basic = basic_map.get(key, {})
        volume = _to_float(row.get("vol", ""))
        normalized.append(
            {
                "ts_code": ts_code,
                "symbol": tushare_to_qlib_symbol(ts_code),
                "date": trade_date,
                "open": row.get("open", ""),
                "high": row.get("high", ""),
                "low": row.get("low", ""),
                "close": row.get("close", ""),
                "pre_close": row.get("pre_close", ""),
                "change": row.get("change", ""),
                "pct_chg": row.get("pct_chg", ""),
                "volume": volume * 100 if volume is not None else "",
                "money": row.get("amount", ""),
                "factor": adj.get("adj_factor", "1.0"),
                "turnover_rate": basic.get("turnover_rate", ""),
                "pe_ttm": basic.get("pe_ttm", ""),
                "pb": basic.get("pb", ""),
                "total_mv": basic.get("total_mv", ""),
            }
        )
    return normalized


def _to_float(value: object) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def export_qlib_ready_files(normalized_rows: list[dict[str, object]], output_dir: Path) -> int:
    grouped: dict[str, list[dict[str, object]]] = {}
    for row in normalized_rows:
        grouped.setdefault(str(row["symbol"]), []).append(row)
    for symbol, rows in tqdm.tqdm(grouped.items(), desc="CSV files", unit="sym"):
        rows.sort(key=lambda item: str(item.get("date", "")))
        atomic_write_csv(output_dir / f"{symbol}.csv", rows, QLIB_READY_FIELDS)
    return len(grouped)


def _fetch_real_rows(client: TushareHttpClient, trade_dates: list[str], sleep_seconds: float) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    daily_rows: list[dict[str, object]] = []
    adj_rows: list[dict[str, object]] = []
    basic_rows: list[dict[str, object]] = []
    for trade_date in tqdm.tqdm(trade_dates, desc="Tushare API", unit="day"):
        daily_rows.extend(client.query("daily", {"trade_date": trade_date}, DAILY_FIELDS, sleep_seconds=sleep_seconds))
        adj_rows.extend(client.query("adj_factor", {"trade_date": trade_date}, ADJ_FACTOR_FIELDS, sleep_seconds=sleep_seconds))
        basic_rows.extend(
            client.query("daily_basic", {"trade_date": trade_date}, DAILY_BASIC_FIELDS, sleep_seconds=sleep_seconds)
        )
    return daily_rows, adj_rows, basic_rows


def ingest_a_share_daily(
    root: Path,
    start_date: str,
    end_date: str,
    sample: bool = False,
    dry_run: bool = False,
    sleep_seconds: float = 0.5,
) -> IngestSummary:
    checkpoint_path = root / "data" / "raw" / "tushare" / "checkpoints" / "daily.json"
    checkpoint = read_checkpoint(checkpoint_path)
    requested_dates = date_range(start_date, end_date)
    last_success = str(checkpoint.get("last_success_trade_date", ""))
    pending_dates = [day for day in requested_dates if not last_success or day > last_success]

    if dry_run:
        token_state = "present" if _token_available() else "missing"
        return IngestSummary(
            mode="dry_run",
            start_date=start_date,
            end_date=end_date,
            fetched_trade_dates=0,
            normalized_rows=0,
            qlib_ready_files=0,
            checkpoint_path=str(checkpoint_path),
            message=f"TUSHARE_TOKEN {token_state}; {len(pending_dates)} calendar dates would be considered.",
        )

    if sample:
        daily_rows = sample_daily_rows()
        adj_rows = sample_adj_factor_rows()
        basic_rows = sample_daily_basic_rows()
        mode = "sample"
        fetched_dates = len({str(row["trade_date"]) for row in daily_rows})
    else:
        if not _token_available():
            return IngestSummary(
                mode="skipped",
                start_date=start_date,
                end_date=end_date,
                fetched_trade_dates=0,
                normalized_rows=0,
                qlib_ready_files=0,
                checkpoint_path=str(checkpoint_path),
                message="TUSHARE_TOKEN is not set; real fetch skipped. Use --sample or set the token.",
            )
        client = TushareHttpClient.from_env()
        daily_rows, adj_rows, basic_rows = _fetch_real_rows(client, pending_dates, sleep_seconds)
        mode = "real"
        fetched_dates = len(pending_dates)

    raw_daily_path = root / "data" / "raw" / "tushare" / "daily" / "daily.csv"
    raw_adj_path = root / "data" / "raw" / "tushare" / "adj_factor" / "adj_factor.csv"
    raw_basic_path = root / "data" / "raw" / "tushare" / "daily_basic" / "daily_basic.csv"
    normalized_path = root / "data" / "normalized" / "a_share" / "daily.csv"
    qlib_ready_dir = root / "data" / "qlib_ready" / "a_share" / "daily"

    append_deduplicate_csv(raw_daily_path, daily_rows, ["ts_code", "trade_date"], DAILY_FIELDS, ["trade_date", "ts_code"])
    append_deduplicate_csv(raw_adj_path, adj_rows, ["ts_code", "trade_date"], ADJ_FACTOR_FIELDS, ["trade_date", "ts_code"])
    append_deduplicate_csv(raw_basic_path, basic_rows, ["ts_code", "trade_date"], DAILY_BASIC_FIELDS, ["trade_date", "ts_code"])
    normalized_rows = normalize_daily_rows(daily_rows, adj_rows, basic_rows)
    total_rows = append_deduplicate_csv(
        normalized_path,
        normalized_rows,
        ["ts_code", "date"],
        NORMALIZED_FIELDS,
        ["symbol", "date"],
    )
    all_normalized = _read_normalized_for_export(normalized_path)
    qlib_ready_files = export_qlib_ready_files(all_normalized, qlib_ready_dir)
    if daily_rows:
        write_checkpoint(
            checkpoint_path,
            {
                "last_success_trade_date": max(str(row["trade_date"]) for row in daily_rows),
                "mode": mode,
                "row_count": total_rows,
            },
        )
    return IngestSummary(
        mode=mode,
        start_date=start_date,
        end_date=end_date,
        fetched_trade_dates=fetched_dates,
        normalized_rows=total_rows,
        qlib_ready_files=qlib_ready_files,
        checkpoint_path=str(checkpoint_path),
        message="ingestion complete",
    )


def _read_normalized_for_export(path: Path) -> list[dict[str, object]]:
    import csv

    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def _token_available() -> bool:
    try:
        _ = build_tushare_settings().token
        return True
    except RuntimeError:
        return False
