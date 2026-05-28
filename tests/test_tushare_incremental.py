from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from data_pipeline import run_incremental_daily
from data_pipeline.tushare_incremental import _with_overlap
from data_pipeline.tushare_storage import read_table


class TestTushareIncremental(unittest.TestCase):
    def test_demo_incremental_upserts_without_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = run_incremental_daily("2025-01-01", "2025-01-10", "demo", root)
            second = run_incremental_daily("2025-01-01", "2025-01-15", "demo", root)
            raw = read_table(first.raw_path)
            self.assertGreater(second.rows, first.rows)
            self.assertFalse(raw.duplicated(["ts_code", "trade_date"]).any())

    def test_overlap_uses_last_end_window_for_repeated_start(self) -> None:
        fetch_start = _with_overlap("20250101", {"last_start": "20250101", "last_end": "20260520"}, 10)
        self.assertEqual(fetch_start, "20260510")

    def test_overlap_respects_earlier_requested_start(self) -> None:
        fetch_start = _with_overlap("20240101", {"last_start": "20250101", "last_end": "20260520"}, 10)
        self.assertEqual(fetch_start, "20240101")


if __name__ == "__main__":
    unittest.main()
