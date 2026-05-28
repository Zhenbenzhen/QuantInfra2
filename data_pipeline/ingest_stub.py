from __future__ import annotations

import csv
from pathlib import Path


def tushare_to_qlib_symbol(ts_code: str) -> str:
    """Convert Tushare symbols like 600000.SH to Qlib symbols like SH600000."""

    code, exchange = ts_code.split(".", maxsplit=1)
    return f"{exchange.upper()}{code}"


def load_sample_raw_prices(path: str | Path | None = None) -> list[dict[str, str]]:
    sample_path = Path(path or Path(__file__).with_name("sample_raw_prices.csv"))
    with sample_path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def normalize_sample_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for row in rows:
        item = dict(row)
        item["symbol"] = tushare_to_qlib_symbol(item["ts_code"])
        item["date"] = item.pop("trade_date")
        normalized.append(item)
    return normalized
