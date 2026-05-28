from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd

DEMO_CODES = ["600000.SH", "000001.SZ", "600519.SH", "000858.SZ", "300750.SZ"]


def business_dates(start: str, end: str) -> pd.DatetimeIndex:
    return pd.date_range(start=start, end=end, freq="B")


def generate_demo_daily(start: str, end: str, symbols: list[str] | None = None) -> pd.DataFrame:
    codes = symbols or DEMO_CODES
    rows: list[dict[str, object]] = []
    dates = business_dates(start, end)
    for idx, ts_code in enumerate(codes):
        rng = np.random.default_rng(20250101 + idx)
        base = 8 + idx * 12
        trend = np.linspace(0, 3 + idx, len(dates))
        seasonal = np.sin(np.linspace(0, 8, len(dates))) * (0.4 + idx * 0.03)
        noise = rng.normal(0, 0.18, len(dates)).cumsum() * 0.05
        close = np.maximum(base + trend + seasonal + noise, 1.0)
        open_ = close * (1 + rng.normal(0, 0.006, len(dates)))
        high = np.maximum(open_, close) * (1 + rng.uniform(0.001, 0.018, len(dates)))
        low = np.minimum(open_, close) * (1 - rng.uniform(0.001, 0.018, len(dates)))
        vol = rng.integers(800_000, 8_000_000, len(dates))
        amount = vol * close * 100
        for date, o, h, l, c, v, a in zip(dates, open_, high, low, close, vol, amount, strict=False):
            rows.append(
                {
                    "ts_code": ts_code,
                    "trade_date": datetime.strftime(date, "%Y%m%d"),
                    "open": round(float(o), 4),
                    "high": round(float(h), 4),
                    "low": round(float(l), 4),
                    "close": round(float(c), 4),
                    "vol": int(v),
                    "amount": round(float(a), 2),
                }
            )
    return pd.DataFrame(rows)
