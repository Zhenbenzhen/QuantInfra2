from __future__ import annotations

import os
import unittest

from data_pipeline import build_tushare_settings


class TestTushareSettings(unittest.TestCase):
    def test_tushare_settings_require_env(self) -> None:
        old = os.environ.pop("TUSHARE_TOKEN", None)
        try:
            with self.assertRaises(RuntimeError):
                _ = build_tushare_settings().token
        finally:
            if old is not None:
                os.environ["TUSHARE_TOKEN"] = old


if __name__ == "__main__":
    unittest.main()
