from __future__ import annotations

import unittest
from pathlib import Path


class TestSecretPolicy(unittest.TestCase):
    def test_env_example_has_no_secret_values(self) -> None:
        root = Path(__file__).resolve().parents[1]
        env_file = root / ".env.example"
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            key, _, value = line.partition("=")
            if key.endswith(("TOKEN", "API_KEY")):
                self.assertEqual(value, "", key)

    def test_no_obvious_secret_literals_in_project_text(self) -> None:
        root = Path(__file__).resolve().parents[1]
        forbidden_fragments = [
            "s" + "k-",
            "Bearer" + " ",
            "tushare" + "_token=",
            "api" + "_key=",
        ]
        text_suffixes = {".py", ".ps1", ".md", ".yaml", ".yml", ".json", ".toml", ".txt", ".csv", ".example"}
        for path in root.rglob("*"):
            if {".venv", ".venv312", ".envs", "__pycache__", ".pytest_cache"}.intersection(path.parts):
                continue
            if not path.is_file() or path.suffix.lower() not in text_suffixes:
                continue
            text = path.read_text(encoding="utf-8")
            for fragment in forbidden_fragments:
                self.assertNotIn(fragment, text, str(path.relative_to(root)))


if __name__ == "__main__":
    unittest.main()
