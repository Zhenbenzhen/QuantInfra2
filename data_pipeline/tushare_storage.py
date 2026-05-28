from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def read_table(path: str | Path) -> pd.DataFrame:
    file_path = Path(path)
    if not file_path.exists():
        return pd.DataFrame()
    if file_path.suffix.lower() == ".parquet":
        return pd.read_parquet(file_path)
    return pd.read_csv(file_path, dtype={"trade_date": str, "date": str})


def write_table(df: pd.DataFrame, path: str | Path) -> None:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    if file_path.suffix.lower() == ".parquet":
        df.to_parquet(file_path, index=False)
    else:
        df.to_csv(file_path, index=False, encoding="utf-8")


def upsert_rows(existing: pd.DataFrame, incoming: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    if existing.empty:
        result = incoming.copy()
    elif incoming.empty:
        result = existing.copy()
    else:
        result = pd.concat([existing, incoming], ignore_index=True)
    if result.empty:
        return result
    result = result.drop_duplicates(subset=keys, keep="last")
    sort_keys = [key for key in keys if key in result.columns]
    return result.sort_values(sort_keys).reset_index(drop=True)


def load_state(path: str | Path) -> dict[str, object]:
    file_path = Path(path)
    if not file_path.exists():
        return {}
    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_state(state: dict[str, object], path: str | Path) -> None:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("w", encoding="utf-8") as file:
        json.dump(state, file, indent=2, ensure_ascii=False)
