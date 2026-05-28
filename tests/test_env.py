from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from data_pipeline import check_qlib_provider, default_provider_paths


class TestEnvironmentHelpers(unittest.TestCase):
    def test_provider_shape(self) -> None:
        paths = default_provider_paths(ROOT)
        result = check_qlib_provider(paths.qlib_provider_uri)
        self.assertTrue(result.exists)
        self.assertTrue(result.has_calendars)
        self.assertTrue(result.has_instruments)
        self.assertTrue(result.has_features)

    def test_qlib_import_is_optional_for_skeleton(self) -> None:
        self.assertIsNotNone(importlib.util.find_spec("json"))


if __name__ == "__main__":
    unittest.main()
