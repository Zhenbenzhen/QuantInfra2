"""Qlib DataHandlerLP config builder for the main-board multi-factor library.

Produces a dict config suitable for use in qrun YAML or
init_instance_by_config.  The config references the 12-expression-factor
library defined in factor_store.alpha_library.

Label: 5-day forward return (t+5 vs t).
"""

from __future__ import annotations

from factor_store.alpha_library import build_mainboard_expression_factors


def build_mainboard_factor_handler_config(
    instruments: str = "csi300",
    start_time: str = "2023-01-01",
    end_time: str = "2026-05-18",
) -> dict[str, object]:
    """Build a Qlib DataHandlerLP-compatible config for the 12-factor library.

    Args:
        instruments: Qlib instrument name (market pool) or path to custom file.
        start_time: Dataset start (inclusive).
        end_time: Dataset end (inclusive).

    Returns:
        Nested dict config accepted by DataHandlerLP.
    """
    fields, names = build_mainboard_expression_factors()

    return {
        "class": "DataHandlerLP",
        "module_path": "qlib.data.dataset.handler",
        "kwargs": {
            "instruments": instruments,
            "start_time": start_time,
            "end_time": end_time,
            "data_loader": {
                "class": "QlibDataLoader",
                "module_path": "qlib.data.dataset.loader",
                "kwargs": {
                    "config": {
                        "feature": (fields, names),
                        # Label: 1-day forward return (t+1 / t - 1)
                        # Ref(close, -1) = close at t+1 (next trading day)
                        "label": (
                            ["Ref($close, -1) / $close - 1"],
                            ["LABEL_R1D"],
                        ),
                    },
                },
            },
        },
    }
