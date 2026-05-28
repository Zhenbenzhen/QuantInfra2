from __future__ import annotations

RAW_DAILY_COLUMNS = ["ts_code", "trade_date", "open", "high", "low", "close", "vol", "amount"]
NORMALIZED_DAILY_COLUMNS = [
    "symbol",
    "date",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "money",
    "factor",
    "source_ts_code",
]
DAILY_KEY_COLUMNS = ["ts_code", "trade_date"]


def tushare_to_qlib_symbol(ts_code: str) -> str:
    code, exchange = ts_code.split(".", maxsplit=1)
    return f"{exchange.upper()}{code}"
