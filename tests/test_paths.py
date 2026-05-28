from __future__ import annotations

import unittest
from pathlib import Path


class TestPaths(unittest.TestCase):
    def test_required_directories_exist(self) -> None:
        root = Path(__file__).resolve().parents[1]
        for relative in [
            "configs",
            "data_pipeline",
            "factor_store",
            "handlers",
            "reports",
            "scripts",
            "data",
            "runs",
            "tests",
        ]:
            self.assertTrue((root / relative).exists(), relative)


if __name__ == "__main__":
    unittest.main()
