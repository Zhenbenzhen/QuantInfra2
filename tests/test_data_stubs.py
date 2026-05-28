from __future__ import annotations

import unittest
from pathlib import Path


class TestDataStubs(unittest.TestCase):
    def test_artifact_json_exists(self) -> None:
        root = Path(__file__).resolve().parents[1]
        path = root / "reports" / "artifacts" / "lgbm_backtest_summary.json"
        self.assertTrue(path.exists(), str(path))


if __name__ == "__main__":
    unittest.main()
