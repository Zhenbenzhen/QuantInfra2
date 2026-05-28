"""Data ingestion and validation helpers for the local quant platform."""

from .check_data import DataCheckResult, check_qlib_provider
from .build_qlib_ready import build_qlib_ready_daily
from .demo_data import generate_demo_daily
from .provider_registry import ProviderPaths, default_provider_paths
from .tushare_client import TushareSettings, build_tushare_settings
from .tushare_incremental import IncrementalResult, normalize_daily, run_incremental_daily

__all__ = [
    "DataCheckResult",
    "ProviderPaths",
    "TushareSettings",
    "IncrementalResult",
    "build_qlib_ready_daily",
    "build_tushare_settings",
    "check_qlib_provider",
    "default_provider_paths",
    "generate_demo_daily",
    "normalize_daily",
    "run_incremental_daily",
]
