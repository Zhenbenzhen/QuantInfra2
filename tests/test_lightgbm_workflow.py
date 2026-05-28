"""Smoke tests for the multi-factor LightGBM main-board workflow."""

from __future__ import annotations

import unittest
from pathlib import Path

from factor_store.alpha_library import build_mainboard_expression_factors
from factor_store.main_board_universe import (
    filter_main_board_symbols,
    is_main_board_stock,
)


class TestAlphaLibrary(unittest.TestCase):
    """Verify the 12-factor expression library."""

    def test_factor_count(self) -> None:
        fields, names = build_mainboard_expression_factors()
        self.assertGreaterEqual(len(fields), 12)
        self.assertEqual(len(fields), len(names))

    def test_factors_are_expressions(self) -> None:
        fields, names = build_mainboard_expression_factors()
        for f, n in zip(fields, names, strict=True):
            self.assertIsInstance(f, str)
            self.assertIsInstance(n, str)
            self.assertIn("$", f)

    def test_factor_names_unique(self) -> None:
        _, names = build_mainboard_expression_factors()
        self.assertEqual(len(names), len(set(names)))


class TestMainBoardUniverse(unittest.TestCase):
    """Verify main-board filtering logic."""

    def test_sh_main_board_included(self) -> None:
        self.assertTrue(is_main_board_stock("SH600000"))
        self.assertTrue(is_main_board_stock("SH601012"))
        self.assertTrue(is_main_board_stock("SH603259"))

    def test_sz_main_board_included(self) -> None:
        self.assertTrue(is_main_board_stock("SZ000001"))
        self.assertTrue(is_main_board_stock("SZ001234"))

    def test_sme_board_default_included(self) -> None:
        self.assertTrue(is_main_board_stock("SZ002001"))

    def test_star_excluded(self) -> None:
        self.assertFalse(is_main_board_stock("SH688001"))

    def test_chinext_excluded(self) -> None:
        self.assertFalse(is_main_board_stock("SZ300001"))

    def test_bse_excluded(self) -> None:
        self.assertFalse(is_main_board_stock("BJ800001"))

    def test_filter_main_board(self) -> None:
        samples = [
            "SH600000",
            "SH688001",
            "SZ000001",
            "SZ300001",
            "SH601012",
            "BJ800001",
        ]
        filtered = filter_main_board_symbols(samples)
        self.assertListEqual(sorted(filtered), ["SH600000", "SH601012", "SZ000001"])


class TestHandlerConfig(unittest.TestCase):
    """Verify the handler config builder composes correctly."""

    def test_config_has_required_keys(self) -> None:
        from handlers.mainboard_factor_handler import build_mainboard_factor_handler_config

        config = build_mainboard_factor_handler_config()
        self.assertEqual(config["class"], "DataHandlerLP")
        kwargs = config["kwargs"]
        self.assertIn("data_loader", kwargs)
        loader_config = kwargs["data_loader"]["kwargs"]["config"]
        features, names = loader_config["feature"]
        labels, label_names = loader_config["label"]
        self.assertGreaterEqual(len(features), 12)
        self.assertEqual(len(labels), 1)
        self.assertEqual(label_names, ["LABEL_R1D"])


if __name__ == "__main__":
    unittest.main()
