from __future__ import annotations

import csv
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Iterable


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def atomic_write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", delete=False, dir=path.parent) as temp:
        writer = csv.DictWriter(temp, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})
        temp_path = Path(temp.name)
    temp_path.replace(path)


def append_deduplicate_csv(
    path: Path,
    new_rows: Iterable[dict[str, object]],
    keys: list[str],
    fieldnames: list[str],
    sort_keys: list[str] | None = None,
) -> int:
    existing = read_csv_rows(path)
    merged: dict[tuple[str, ...], dict[str, object]] = {}
    for row in existing:
        merged[tuple(str(row.get(key, "")) for key in keys)] = row
    for row in new_rows:
        merged[tuple(str(row.get(key, "")) for key in keys)] = row
    rows = list(merged.values())
    if sort_keys:
        rows.sort(key=lambda item: tuple(str(item.get(key, "")) for key in sort_keys))
    atomic_write_csv(path, rows, fieldnames)
    return len(rows)


def read_checkpoint(path: Path) -> dict[str, object]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_checkpoint(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    temp_path.replace(path)
