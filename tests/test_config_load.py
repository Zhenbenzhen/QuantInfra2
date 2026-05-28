from __future__ import annotations

import unittest
from pathlib import Path


class TestConfigLoad(unittest.TestCase):
    def test_yaml_files_are_non_empty_and_use_spaces(self) -> None:
        root = Path(__file__).resolve().parents[1]
        yaml_files = list((root / "configs").rglob("*.yaml"))
        self.assertGreater(len(yaml_files), 0)
        for path in yaml_files:
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.strip(), str(path))
            self.assertNotIn("\t", text, str(path))


if __name__ == "__main__":
    unittest.main()
