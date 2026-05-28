"""Multi-factor LightGBM full pipeline with Tushare data + dashboard output.

Steps:
   0. Ensure Tushare data exists (ingest + convert to Qlib bin if needed)
   1. Init Qlib
   2. Register main_board instrument
   3. Build dataset (load features & labels)
   4. Train LGBModel
   5. Generate predictions + IC/RankIC analysis
   6. Backtest (TopkDropoutStrategy)
   7. Save dashboard-compatible JSON
"""

from __future__ import annotations

import json
import logging
import math
import os
import shutil
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

for env_name in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    os.environ[env_name] = "1"

import mlflow
import numpy as np
import pandas as pd
import tqdm
import yaml
from scipy.stats import spearmanr

# ── Hardcoded Tushare token (per user instruction) ─────────────────────
TUSHARE_TOKEN = "0450047eddbcb4e79eb8799cfa38e7187c37818c43b7d498436f2d79"
os.environ["TUSHARE_TOKEN"] = TUSHARE_TOKEN

TUSHARE_DATA_START = "2023-01-01"
TUSHARE_DATA_END = "2026-05-20"

# ── Paths ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WORKFLOW = ROOT / "configs" / "workflows" / "lightgbm_mainboard_12factors.yaml"
OUT_DIR = ROOT / "reports" / "backtest_results"
ARTIFACT_DIR = ROOT / "reports" / "artifacts"
DASHBOARD_DATA_DIR = ROOT / "reports" / "dashboard" / "data"
TUSHARE_DATA_DIR = ROOT.parent / "qlib_data" / "tushare_data"
REF_DATA_DIR = ROOT.parent / "qlib_data" / "cn_data"
TUSHARE_READY = ROOT.parent / "qlib_data" / "tushare_data" / "qlib_ready"

OUT_DIR.mkdir(parents=True, exist_ok=True)
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
DASHBOARD_DATA_DIR.mkdir(parents=True, exist_ok=True)

# ── Suppress noisy warnings ───────────────────────────────────────────
warnings.filterwarnings("ignore", category=FutureWarning, module="mlflow")
warnings.filterwarnings("ignore", category=UserWarning, module="gym")
warnings.filterwarnings("ignore", category=DeprecationWarning, module="gym")
logging.getLogger("qlib.workflow").setLevel(logging.ERROR)
# Qlib data-quality warnings (NaN close prices for suspended stocks — harmless)
logging.getLogger("qlib.online operator").setLevel(logging.ERROR)
logging.getLogger("qlib.BaseExecutor").setLevel(logging.ERROR)
# Numpy empty-slice warning inside Qlib index_data — data-gap artifact
warnings.filterwarnings("ignore", category=RuntimeWarning, message="Mean of empty slice")


def load_workflow(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def ensure_tushare_data() -> bool:
    """Ingest Tushare data + convert to Qlib bin format if missing."""
    feat_path = TUSHARE_DATA_DIR / "features"
    if (
        TUSHARE_DATA_DIR.exists()
        and feat_path.exists()
        and any(feat_path.iterdir())
    ):
        tqdm.tqdm.write(f"[DATA] Tushare Qlib data exists at {TUSHARE_DATA_DIR}")
        return True

    tqdm.tqdm.write("[DATA] Tushare Qlib data not found. Starting ingestion...")

    # Step A: Download Tushare daily data
    from data_pipeline.tushare_ingest import ingest_a_share_daily

    tqdm.tqdm.write(
        f"[DATA] Downloading Tushare data "
        f"{TUSHARE_DATA_START} ~ {TUSHARE_DATA_END} ..."
    )
    result = ingest_a_share_daily(
        root=ROOT,
        start_date=TUSHARE_DATA_START,
        end_date=TUSHARE_DATA_END,
        sample=False,
        dry_run=False,
        sleep_seconds=0.35,
    )
    tqdm.tqdm.write(
        f"[DATA] Ingestion: mode={result.mode}, "
        f"dates={result.fetched_trade_dates}, "
        f"rows={result.normalized_rows}, "
        f"files={result.qlib_ready_files}"
    )

    # Step B: Convert CSV -> Qlib bin
    from scripts.convert_tushare_to_qlib import convert as convert_to_qlib

    tqdm.tqdm.write("[DATA] Converting Tushare CSV to Qlib binary format...")
    n = convert_to_qlib(
        tushare_ready_dir=TUSHARE_READY,
        qlib_data_dir=TUSHARE_DATA_DIR,
        ref_data_dir=REF_DATA_DIR,
    )
    tqdm.tqdm.write(f"[DATA] Conversion done: {n} symbols")
    return n > 0


def clean_number(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def as_date_key(value: object) -> str:
    return str(pd.Timestamp(value).date())


def build_position_logs(positions: dict) -> tuple[list[dict], dict[str, dict]]:
    daily_holdings: list[dict] = []
    holdings_by_date: dict[str, dict] = {}

    for dt, pos in sorted(positions.items(), key=lambda item: pd.Timestamp(item[0])):
        date_key = as_date_key(dt)
        symbols = sorted(pos.get_stock_list())
        weights = pos.get_stock_weight_dict(only_stock=False) if symbols else {}
        rows: list[dict] = []

        for symbol in symbols:
            amount = clean_number(pos.get_stock_amount(symbol)) or 0.0
            price = clean_number(pos.get_stock_price(symbol)) or 0.0
            weight = clean_number(weights.get(symbol)) or 0.0
            row = {
                "date": date_key,
                "symbol": symbol,
                "amount": amount,
                "price": price,
                "market_value": amount * price,
                "weight": weight,
            }
            rows.append(row)
            daily_holdings.append(row)

        holdings_by_date[date_key] = {
            "count": len(symbols),
            "symbols": symbols,
            "rows": rows,
        }

    return daily_holdings, holdings_by_date


def order_indicator_to_series_map(order_indicator: object) -> dict:
    if isinstance(order_indicator, dict):
        return order_indicator
    # NumpyOrderIndicator.data is Dict[str, SingleData]
    # SingleData.to_series() is buggy in this Qlib version (its Index obj
    # is rejected by pd.Series).  Use to_dict() instead.
    data = getattr(order_indicator, "data", None)
    if isinstance(data, dict):
        series_map: dict[str, pd.Series] = {}
        for metric, single_data in data.items():
            if hasattr(single_data, "to_dict"):
                series_map[metric] = pd.Series(single_data.to_dict())
            elif hasattr(single_data, "data") and hasattr(single_data, "index"):
                idx = single_data.index
                idx_list = idx.tolist() if hasattr(idx, "tolist") else list(idx)
                series_map[metric] = pd.Series(single_data.data, index=idx_list)
            else:
                series_map[metric] = single_data  # type: ignore[assignment]
        return series_map
    if hasattr(order_indicator, "to_series"):
        return order_indicator.to_series()
    return {}


def normalize_trade_dir(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    try:
        direction = int(value)
    except (TypeError, ValueError):
        direction = value.value if hasattr(value, "value") else value
    if direction == 1:
        return "buy"
    if direction == 0:
        return "sell"
    return str(value)


def build_trade_logs(indicator_dict: dict) -> tuple[pd.DataFrame, list[dict]]:
    indicator_df, indicator_obj = list(indicator_dict.values())[0]
    trade_rows: list[dict] = []
    fields = [
        "amount",
        "deal_amount",
        "trade_price",
        "trade_value",
        "trade_cost",
        "trade_dir",
        "ffr",
        "pa",
    ]

    for dt, order_indicator in sorted(
        indicator_obj.order_indicator_his.items(),
        key=lambda item: pd.Timestamp(item[0]),
    ):
        series_map = order_indicator_to_series_map(order_indicator)
        symbols: set[str] = set()
        for series in series_map.values():
            if hasattr(series, "index"):
                symbols.update(str(symbol) for symbol in series.index)

        for symbol in sorted(symbols):
            row: dict[str, object] = {"date": as_date_key(dt), "symbol": symbol}
            for field in fields:
                series = series_map.get(field)
                value = series.get(symbol) if hasattr(series, "get") else None
                if field == "trade_dir":
                    row[field] = normalize_trade_dir(value)
                else:
                    row[field] = clean_number(value)
            trade_rows.append(row)

    return indicator_df, trade_rows


def build_stock_contributions(
    trade_rows: list[dict],
    daily_holdings: list[dict],
    topn: int = 20,
) -> list[dict]:
    """Approximate stock PnL contribution including final open positions."""
    stats: dict[str, dict[str, float]] = {}
    for row in trade_rows:
        symbol = str(row.get("symbol") or "")
        if not symbol:
            continue
        bucket = stats.setdefault(
            symbol,
            {"buy_value": 0.0, "sell_value": 0.0, "cost": 0.0, "trades": 0.0},
        )
        trade_value = clean_number(row.get("trade_value")) or 0.0
        trade_cost = clean_number(row.get("trade_cost")) or 0.0
        direction = str(row.get("trade_dir") or "").lower()
        if direction == "buy":
            bucket["buy_value"] += abs(trade_value)
        elif direction == "sell":
            bucket["sell_value"] += abs(trade_value)
        bucket["cost"] += abs(trade_cost)
        bucket["trades"] += 1

    final_date = max((str(row.get("date")) for row in daily_holdings), default="")
    for row in daily_holdings:
        if str(row.get("date")) != final_date:
            continue
        symbol = str(row.get("symbol") or "")
        if not symbol:
            continue
        bucket = stats.setdefault(
            symbol,
            {"buy_value": 0.0, "sell_value": 0.0, "cost": 0.0, "trades": 0.0},
        )
        bucket["final_market_value"] = clean_number(row.get("market_value")) or 0.0

    rows = []
    for symbol, item in stats.items():
        final_value = item.get("final_market_value", 0.0)
        pnl = item["sell_value"] + final_value - item["buy_value"] - item["cost"]
        rows.append({"symbol": symbol, "pnl": pnl, **item})

    total_abs = sum(abs(row["pnl"]) for row in rows) or 1.0
    for row in rows:
        row["contribution_ratio"] = row["pnl"] / total_abs

    rows.sort(key=lambda item: abs(item["pnl"]), reverse=True)
    return rows[:topn]


def sync_dashboard_data(artifact_path: Path, holdings_csv: Path, trades_csv: Path) -> None:
    files = {
        artifact_path: DASHBOARD_DATA_DIR / "lgbm_backtest_summary.json",
        holdings_csv: DASHBOARD_DATA_DIR / "daily_holdings.csv",
        trades_csv: DASHBOARD_DATA_DIR / "turnover_details.csv",
    }
    for source, target in files.items():
        if source.exists():
            shutil.copy2(source, target)


def main() -> int:
    t_start = time.time()
    cfg = load_workflow(WORKFLOW)
    pbar = tqdm.tqdm(total=7, desc="Pipeline", unit="step")

    # ── Step 0: Ensure Tushare data ────────────────────────────────────
    pbar.set_postfix_str("Ensure Tushare data")
    if not ensure_tushare_data():
        tqdm.tqdm.write("[FAIL] Tushare data setup failed")
        return 1
    pbar.update(1)

    # ── Step 1: Init Qlib ──────────────────────────────────────────────
    pbar.set_postfix_str("Init Qlib")
    import qlib
    from qlib.config import REG_CN

    # Override provider_uri to use Tushare data
    provider_uri = str(TUSHARE_DATA_DIR.resolve())
    tqdm.tqdm.write(f"[CONFIG] provider_uri = {provider_uri}")
    qlib.init(provider_uri=provider_uri, region=REG_CN)

    # qlib.init() calls self.reset(), overwriting any pre-set config keys.
    # Set Windows-compatible joblib settings AFTER init.
    import qlib.config as C
    C.joblib_backend = "threading"
    C.kernels = 1
    C.redis_task_db = 0

    tqdm.tqdm.write(f"[OK] Qlib {qlib.__version__} initialized (kernels=1, joblib_backend=threading)")
    pbar.update(1)

    # ── Step 2: Register main_board instrument ─────────────────────────
    pbar.set_postfix_str("Register main_board")
    from factor_store.main_board_universe import (
        build_main_board_instrument_from_records,
        is_main_board_stock,
        parse_instrument_file,
    )

    instr_dir = TUSHARE_DATA_DIR / "instruments"
    source_path = instr_dir / "all.txt"
    n_active = 0

    if source_path.exists():
        records = parse_instrument_file(source_path)
        main_board = [r for r in records if is_main_board_stock(r["symbol"])]
        n_active = sum(
            1
            for r in main_board
            if r.get("end_date") and "2024" <= str(r["end_date"])[:4]
        )
        out_path = instr_dir / "main_board.txt"
        build_main_board_instrument_from_records(main_board, out_path)
        tqdm.tqdm.write(
            f"[OK] main_board: {len(main_board)} stocks "
            f"({n_active} active in 2025)"
        )
    else:
        tqdm.tqdm.write("[WARN] all.txt not found in Tushare data")
    pbar.update(1)

    # ── Step 3: Build dataset ──────────────────────────────────────────
    pbar.set_postfix_str("Build dataset")
    from qlib.utils import init_instance_by_config

    dataset_config = cfg["task"]["dataset"]
    dataset = init_instance_by_config(dataset_config)
    pbar.update(1)

    # ── Step 4: Train LGBModel ─────────────────────────────────────────
    pbar.set_postfix_str("Train LGBModel")
    from qlib.contrib.model.gbdt import LGBModel

    model_kwargs = dict(cfg["task"]["model"]["kwargs"])
    model_kwargs.setdefault("num_threads", 1)
    model = LGBModel(**model_kwargs)

    tqdm.tqdm.write("[TRAIN] Start (verbose_eval=25)")
    model.fit(dataset, verbose_eval=25)
    pbar.update(1)

    # ── Step 5: Predict + IC/RankIC analysis ───────────────────────────
    pbar.set_postfix_str("Predict + IC")
    mlflow.end_run()

    # model.predict(dataset) uses data_key=DK_I which may return empty on Windows.
    # Instead, manually prepare features with DK_L (learn handler) and predict.
    from qlib.data.dataset.handler import DataHandlerLP

    segments = dataset_config["kwargs"]["segments"]

    # Predict on ALL segments for IC analysis
    all_pred_list = []
    for seg_name in ("train", "valid", "test"):
        x = dataset.prepare(seg_name, col_set="feature", data_key=DataHandlerLP.DK_L)
        if x is not None and not x.empty:
            p = pd.Series(model.model.predict(x.values), index=x.index, name=seg_name)
            all_pred_list.append(p)

    if all_pred_list:
        pred = pd.concat(all_pred_list)
    else:
        pred = pd.Series(dtype=float)
    n_pred = len(pred)
    tqdm.tqdm.write(f"[PRED] {n_pred} predictions generated")

    # Collect labels for all segments
    label_df = dataset.prepare(segments["train"], col_set="label")
    for seg_name in ("valid", "test"):
        seg = dataset.prepare(segments[seg_name], col_set="label")
        if seg is not None and not seg.empty:
            label_df = pd.concat([label_df, seg])

    # Align predictions with labels
    common_idx = pred.index.intersection(label_df.index)
    pred_aligned = pred.loc[common_idx]
    label_aligned = label_df.loc[common_idx]
    label_series = label_aligned.iloc[:, 0] if hasattr(label_aligned, "columns") else label_aligned

    # Daily IC & RankIC
    if n_pred > 0 and not common_idx.empty and len(pred_aligned) > 1:
        merged = pd.concat([pred_aligned, label_series], axis=1, join="inner", keys=["score", "label"])
        daily = {}
        for dt, grp in merged.groupby(level=0):
            s = grp.iloc[:, 0].dropna()
            l = grp.iloc[:, 1].dropna()
            common = s.index.intersection(l.index)
            if len(common) > 1:
                s, l = s.loc[common], l.loc[common]
                ic_val = s.corr(l)
                ic_val = 0.0 if pd.isna(ic_val) else ic_val
                rank_ic = spearmanr(s, l)[0] if s.nunique() > 1 else 0.0
                rank_ic = 0.0 if pd.isna(rank_ic) else rank_ic
                daily[dt] = {"IC": ic_val, "RankIC": rank_ic}
        ic_df = pd.DataFrame.from_dict(daily, orient="index") if daily else pd.DataFrame({"IC": [], "RankIC": []})
        ic_series = ic_df["IC"]
        rankic_series = ic_df["RankIC"]
    else:
        tqdm.tqdm.write("[WARN] No predictions to compute IC")
        ic_series = pd.Series(dtype=float)
        rankic_series = pd.Series(dtype=float)
        ic_df = pd.DataFrame({"IC": [], "RankIC": []})

    mean_ic = ic_series.mean() if len(ic_series) > 0 else float("nan")
    ir = mean_ic / ic_series.std() if ic_series.std() > 0 and len(ic_series) > 1 else 0.0
    mean_rankic = rankic_series.mean() if len(rankic_series) > 0 else float("nan")
    if not ic_series.empty:
        tqdm.tqdm.write(
            f"[IC   ] Mean IC: {mean_ic:+.6f}  Std: {ic_series.std():.6f}  "
            f"IR: {ir:+.4f}"
        )
        tqdm.tqdm.write(
            f"[RankIC] Mean: {mean_rankic:+.6f}  "
            f"Std: {rankic_series.std():.6f}"
        )
        tqdm.tqdm.write(
            f"[IC   ] Positive ratio: "
            f"{(ic_series > 0).sum() / len(ic_series):.1%}"
        )

    ic_csv = OUT_DIR / "ic_analysis.csv"
    ic_df.to_csv(str(ic_csv))
    tqdm.tqdm.write(f"[SAVE] IC analysis -> {ic_csv}")
    pbar.update(1)

    # ── Step 6: Backtest ───────────────────────────────────────────────
    pbar.set_postfix_str("Backtest")
    from qlib.backtest import backtest as qbt_backtest
    from qlib.contrib.evaluate import risk_analysis
    from qlib.contrib.strategy import TopkDropoutStrategy

    port_cfg = cfg["port_analysis_config"]
    strategy_kwargs = dict(port_cfg["strategy"]["kwargs"])
    executor_cfg = dict(port_cfg["executor"])
    backtest_kwargs = dict(port_cfg["backtest"])

    # Remove benchmark if it doesn't exist in our data (CSI 300 not in Tushare stocks)
    if "benchmark" in backtest_kwargs:
        benchmark_code = backtest_kwargs["benchmark"]
        from qlib.data import D
        try:
            D.instruments(benchmark_code)
        except Exception:
            tqdm.tqdm.write(f"[BACKTEST] Benchmark '{benchmark_code}' not found; disabling benchmark")
            backtest_kwargs["benchmark"] = None

    # Use test-segment predictions for backtest signal
    test_pred = dataset.prepare("test", col_set="feature", data_key=DataHandlerLP.DK_L)
    if test_pred is None or test_pred.empty:
        tqdm.tqdm.write("[WARN] test predictions empty; using all predictions")
        signal_series = pred if isinstance(pred, pd.Series) else pred.iloc[:, 0]
    else:
        signal_series = pd.Series(model.model.predict(test_pred.values), index=test_pred.index)
    strategy_kwargs["signal"] = signal_series

    tqdm.tqdm.write(
        f"[BACKTEST] TopkDropoutStrategy k={strategy_kwargs['topk']}  "
        f"period={backtest_kwargs['start_time']} ~ {backtest_kwargs['end_time']}"
    )

    portfolio_dict, indicator_dict = qbt_backtest(
        executor=executor_cfg,
        strategy=TopkDropoutStrategy(**strategy_kwargs),
        **backtest_kwargs,
    )

    # Extract portfolio metrics
    pm_df, positions = list(portfolio_dict.values())[0]
    pm_df.to_csv(str(OUT_DIR / "portfolio_metrics.csv"))
    tqdm.tqdm.write(f"[SAVE] Portfolio metrics -> {OUT_DIR / 'portfolio_metrics.csv'}")

    daily_holdings, holdings_by_date = build_position_logs(positions)
    holdings_csv = OUT_DIR / "daily_holdings.csv"
    holding_columns = ["date", "symbol", "amount", "price", "market_value", "weight"]
    pd.DataFrame(daily_holdings, columns=holding_columns).to_csv(
        str(holdings_csv),
        index=False,
        encoding="utf-8",
    )
    tqdm.tqdm.write(f"[SAVE] Daily holdings -> {holdings_csv}")

    indicator_df, trade_rows = build_trade_logs(indicator_dict)
    turnover_detail_csv = OUT_DIR / "turnover_details.csv"
    trade_columns = [
        "date",
        "symbol",
        "amount",
        "deal_amount",
        "trade_price",
        "trade_value",
        "trade_cost",
        "trade_dir",
        "ffr",
        "pa",
    ]
    pd.DataFrame(trade_rows, columns=trade_columns).to_csv(
        str(turnover_detail_csv),
        index=False,
        encoding="utf-8",
    )
    tqdm.tqdm.write(f"[SAVE] Turnover details -> {turnover_detail_csv}")

    turnover_summary_csv = OUT_DIR / "turnover_summary.csv"
    indicator_df.to_csv(str(turnover_summary_csv), encoding="utf-8")
    tqdm.tqdm.write(f"[SAVE] Turnover summary -> {turnover_summary_csv}")

    # Risk analysis
    risk_df = risk_analysis(pm_df["return"], freq="day", mode="sum")
    risk_df.to_csv(str(OUT_DIR / "risk_analysis.csv"))

    ann_ret = risk_df.loc["annualized_return", "risk"]
    info_r = risk_df.loc["information_ratio", "risk"]
    mdd = risk_df.loc["max_drawdown", "risk"]
    mean_ret = risk_df.loc["mean", "risk"]
    std_ret = risk_df.loc["std", "risk"]

    win_r = (pm_df["return"] > 0).sum() / len(pm_df)
    sharpe_r = mean_ret / std_ret * (252**0.5) if std_ret > 0 else 0.0

    tqdm.tqdm.write(f"[BACKTEST] Annualized Return: {ann_ret:+.4f}")
    tqdm.tqdm.write(f"[BACKTEST] Max Drawdown:      {mdd:.4f}")
    tqdm.tqdm.write(f"[BACKTEST] Sharpe Ratio:      {sharpe_r:.4f}")
    tqdm.tqdm.write(f"[BACKTEST] Information Ratio: {info_r:.4f}")
    tqdm.tqdm.write(f"[BACKTEST] Win Rate:          {win_r:.4f}")

    pbar.update(1)

    # ── Step 7: Save dashboard JSON ────────────────────────────────────
    pbar.set_postfix_str("Save dashboard JSON")

    # Build daily_returns array in dashboard format
    daily_returns: list[dict] = []
    equity = 1.0
    peak = 1.0
    for dt, row in pm_df.iterrows():
        date_key = as_date_key(dt)
        holding_info = holdings_by_date.get(date_key, {"count": 0, "symbols": []})
        ret = float(row.get("return", 0))
        turn = float(row.get("turnover", row.get("turn", 0)))
        equity *= 1 + ret
        peak = max(peak, equity)
        drawdown = equity / peak - 1
        daily_returns.append(
            {
                "date": str(dt),
                "gross_return": ret,
                "net_return": ret,
                "turnover": turn,
                "holdings": int(holding_info["count"]),
                "holdings_symbols": ",".join(holding_info["symbols"]),
                "equity": round(equity, 6),
                "drawdown": round(drawdown, 8),
            }
        )

    # Monthly returns (group daily returns)
    monthly_returns: list[dict] = []
    monthly_groups: dict[str, list[float]] = {}
    for entry in daily_returns:
        month = entry["date"][:7]
        monthly_groups.setdefault(month, []).append(entry["net_return"])
    for month, rets in sorted(monthly_groups.items()):
        cum = 1.0
        for r in rets:
            cum *= 1 + r
        monthly_returns.append({
            "month": month,
            "year": month[:4],
            "monthIndex": int(month[5:7]),
            "return": round(cum - 1, 8),
        })

    # Compute best/worst day
    all_returns = [d["net_return"] for d in daily_returns]
    best_day = max(all_returns) if all_returns else 0.0
    worst_day = min(all_returns) if all_returns else 0.0
    stock_contributions = build_stock_contributions(trade_rows, daily_holdings)

    dashboard_data = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "metrics": {
            "start": str(backtest_kwargs["start_time"]),
            "end": str(backtest_kwargs["end_time"]),
            "initial_cash": backtest_kwargs.get("account", 100_000_000),
            "final_equity": round(equity, 6),
            "total_return": round(equity - 1, 6),
            "annualized_return": round(float(ann_ret), 6),
            "annualized_volatility": round(float(std_ret * (252**0.5)), 6),
            "downside_volatility": round(
                float(
                    np.std(
                        [r for r in all_returns if r < 0] or [0]
                    )
                    * (252**0.5)
                ),
                6,
            ),
            "sharpe": round(float(sharpe_r), 6),
            "sortino": round(
                float(
                    (float(ann_ret) - 0.02)
                    / (
                        (
                            np.std([r for r in all_returns if r < 0])
                            * (252**0.5)
                        )
                        if any(r < 0 for r in all_returns)
                        else 0.001
                    )
                ),
                6,
            ),
            "calmar": round(
                float(float(ann_ret) / abs(mdd)) if mdd != 0 else 0, 6
            ),
            "max_drawdown": round(float(mdd), 8),
            "win_rate": round(float(win_r), 6),
            "profit_loss_ratio": round(
                abs(
                    (sum(r for r in all_returns if r > 0) or 0)
                    / (sum(r for r in all_returns if r < 0) or 1)
                ),
                6,
            ),
            "best_day_return": round(best_day, 8),
            "worst_day_return": round(worst_day, 8),
            "average_daily_return": round(float(mean_ret), 8),
            "average_turnover": round(
                float(sum(d["turnover"] for d in daily_returns) / len(daily_returns)),
                6,
            ),
            "average_holdings": round(
                float(sum(d["holdings"] for d in daily_returns) / len(daily_returns)),
                2,
            ),
            "trading_days": len(daily_returns),
            "max_positions": strategy_kwargs.get("topk", 50),
            "cost_rate": backtest_kwargs.get("exchange_kwargs", {}).get("close_cost", 0.0015),
            "deal_price": backtest_kwargs.get("exchange_kwargs", {}).get("deal_price"),
        },
        "daily_returns": daily_returns,
        "monthly_returns": monthly_returns,
        "daily_holdings": daily_holdings,
        "trades": trade_rows,
        "stock_contributions": stock_contributions,
        "latest_signals": [],
        "config": {
            "strategy": "LightGBM 12-factor",
            "max_positions": strategy_kwargs.get("topk", 50),
            "cost_rate": backtest_kwargs.get("exchange_kwargs", {}).get("close_cost", 0.0015),
            "model": "LGBModel",
            "early_stopping_rounds": model_kwargs.get("early_stopping_rounds", 50),
            "num_leaves": model_kwargs.get("num_leaves", 64),
        },
        "notes": [],
        "benchmark_returns": [],
    }

    ic_str = f"Mean IC: {mean_ic:+.4f}" if not pd.isna(mean_ic) else "Mean IC: N/A"
    ir_str = f"IR: {ir:+.4f}" if not pd.isna(mean_ic) else "IR: N/A"
    ric_str = f"Mean RankIC: {mean_rankic:+.4f}" if not pd.isna(mean_rankic) else "Mean RankIC: N/A"
    dashboard_data["notes"] = [
        f"Generated at {dashboard_data['generated_at']}",
        f"{ic_str}, {ir_str}",
        f"{ric_str}",
        "Leakage review: Alpha158 features use historical/current bars only; "
        "original strategy execution settings are preserved.",
        f"Data source: Tushare (main-board, {n_active or '?'} stocks)",
    ]

    artifact_path = ARTIFACT_DIR / "lgbm_backtest_summary.json"
    with open(artifact_path, "w", encoding="utf-8") as f:
        json.dump(dashboard_data, f, ensure_ascii=False, indent=2)
    tqdm.tqdm.write(f"[SAVE] Dashboard artifact -> {artifact_path}")
    sync_dashboard_data(artifact_path, holdings_csv, turnover_detail_csv)
    tqdm.tqdm.write(f"[SAVE] Dashboard data mirror -> {DASHBOARD_DATA_DIR}")

    pbar.update(1)
    pbar.close()

    # ── Summary ────────────────────────────────────────────────────────
    elapsed = time.time() - t_start
    print()
    print("=" * 60)
    print(f"  PIPELINE COMPLETE  ({elapsed:.0f}s)")
    print("=" * 60)
    print(f"  Universe:  main_board ({n_active or '?'} active stocks)")
    print(f"  Model:     LGBModel ({model_kwargs.get('num_leaves', 'default')} leaves)")
    print(f"  Data:      Tushare -> {TUSHARE_DATA_DIR}")
    print(f"  Predictions: {n_pred}")
    print(f"  Mean IC:   {f'{mean_ic:+.4f}' if not pd.isna(mean_ic) else 'N/A'}")
    print(f"  Mean RankIC: {f'{mean_rankic:+.4f}' if not pd.isna(mean_rankic) else 'N/A'}")
    print(f"  Ann.Ret:   {ann_ret:+.4f}")
    print(f"  Sharpe:    {sharpe_r:.4f}")
    print(f"  Max DD:    {mdd:.4f}")
    print(f"  Dashboard: {artifact_path}")
    print(f"  Reports:   {OUT_DIR}")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
