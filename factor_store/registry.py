from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FactorDefinition:
    factor_id: str
    name: str
    category: str
    factor_type: str
    expression_or_code_path: str
    lookback_window: int
    horizon: str
    status: str


def load_sample_factor_rows(path: str | Path | None = None) -> list[dict[str, str]]:
    sample_path = Path(path or Path(__file__).with_name("sample_factors.csv"))
    with sample_path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))
