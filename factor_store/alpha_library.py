"""Multi-factor expression library (12 factors) for Qlib.

All factors are Qlib expression strings using standard provider field names:
  $open, $high, $low, $close, $volume, $vwap, $money, $factor, $pct_chg, $pre_close

CONVENTION:
  Ref(x, K) with K > 0  => shift data FORWARD (x at t-K today).  HISTORICAL.
  Ref(x, K) with K < 0  => shift data BACKWARD (x at t+K today).  FUTURE.
  Feature factors MUST use K > 0 (or no Ref).
  Label (target) CAN use K < 0.

Categories covered:
  - Momentum / reversal
  - Mean reversion
  - Volatility
  - Liquidity / volume
  - Price pattern
  - Volume-price correlation
"""

from __future__ import annotations


EPS = 1e-12


def build_mainboard_expression_factors() -> tuple[list[str], list[str]]:
    """Return (fields, names) for 12 Qlib expression factors (NO look-ahead).

    Returns:
        fields: List of 12 Qlib expression strings.
        names:  List of 12 short factor names.
    """

    fields: list[str] = [
        # ---- Momentum / Reversal (K>0 = historical) ----
        # 1. 5-day momentum: close vs close 5 days ago (positive = price up)
        "$close / Ref($close, 5) - 1",
        # 2. 20-day momentum
        "$close / Ref($close, 20) - 1",
        # 3. 60-day momentum
        "$close / Ref($close, 60) - 1",
        # 4. Normalized MACD (EMA is always trailing, no Ref needed)
        "(EMA($close, 12) - EMA($close, 26)) / $close",
        # ---- Mean Reversion ----
        # 5. Short: 5-day MA vs current close
        "Mean($close, 5) / $close - 1",
        # 6. Medium: 20-day MA vs current close
        "Mean($close, 20) / $close - 1",
        # ---- Volatility ----
        # 7. 20-day realized volatility (coefficient of variation)
        "Std($close, 20) / (Mean($close, 20) + %s)" % EPS,
        # 8. Daily range ratio (intraday volatility proxy)
        "$high / $low - 1",
        # ---- Liquidity / Volume (trailing) ----
        # 9. Volume ratio: current vs 20-day trailing average
        "$volume / (Mean($volume, 20) + %s)" % EPS,
        # 10. Log dollar volume (absolute liquidity measure)
        "Log($money + 1)",
        # 11. Log of volume * close (value traded scaled)
        "Log($volume * $close / 1e8 + 1)",
        # ---- Price-Volume Interaction ----
        # 12. 10-day trailing price-volume correlation
        "Corr($close, Log($volume + 1), 10)",
    ]

    names: list[str] = [
        "momentum_5d",
        "momentum_20d",
        "momentum_60d",
        "macd_normalized",
        "mean_reversion_5d",
        "mean_reversion_20d",
        "volatility_20d",
        "daily_range",
        "volume_ratio_20d",
        "log_dollar_volume",
        "log_volume_close",
        "price_volume_corr_10d",
    ]

    assert len(fields) == len(names) == 12

    return fields, names
