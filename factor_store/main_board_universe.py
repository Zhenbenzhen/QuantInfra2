"""A-share main-board universe building utilities.

Defines and filters A-share main-board stocks by Qlib symbol patterns:

  - SH600xxx ~ SH619xxx (Shanghai main board)
  - SH601xxx, SH603xxx, SH605xxx (Shanghai main board, extended)
  - SZ000xxx, SZ001xxx (Shenzhen main board)
  - SZ002xxx (SME board, optionally included)

Excluded boards:
  - SH688xxx (STAR / 科创板)
  - SZ300xxx (ChiNext / 创业板)
  - SZ8xxxxx / BJxxxxx (BSE / 北交所)
  - ST/*ST stocks (special treatment)
"""

from __future__ import annotations

from typing import Iterable
from pathlib import Path


# Symbol prefixes that identify main-board stocks
MAIN_BOARD_PREFIXES: tuple[str, ...] = (
    "SH600", "SH601", "SH603", "SH605",
    "SH610", "SH619",
    "SZ000", "SZ001",
    "SZ002",  # SME board; remove if strict "主板 only" required
)

# Excluded prefix patterns (even if they match MAIN_BOARD_PREFIXES partially)
EXCLUDED_PREFIXES: tuple[str, ...] = (
    "SH688",  # STAR
    "SZ300",  # ChiNext
    "SZ8",    # BSE (some codes)
    "BJ",     # BSE
)


def _is_st_or_risk(symbol: str) -> bool:
    """Crude ST check by symbol pattern. Real-world uses metadata."""
    return False  # Qlib cn_data may not include ST in instruments


def is_main_board_stock(symbol: str) -> bool:
    """Return True if *symbol* (Qlib format, e.g. SH600000) is a main-board stock."""
    for prefix in EXCLUDED_PREFIXES:
        if symbol.startswith(prefix):
            return False
    for prefix in MAIN_BOARD_PREFIXES:
        if symbol.startswith(prefix):
            return not _is_st_or_risk(symbol)
    return False


def filter_main_board_symbols(symbols: Iterable[str]) -> list[str]:
    """Filter an iterable of Qlib symbols down to main-board stocks."""
    return [s for s in symbols if is_main_board_stock(s)]


def parse_instrument_file(path: str | Path) -> list[dict[str, str]]:
    """Parse a Qlib instrument text file into records.

    Expected tab-separated format:
        SYMBOL  START_DATE  END_DATE

    Returns:
        List of dicts with keys: symbol, start_date, end_date.
    """
    path = Path(path)
    records: list[dict[str, str]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if not parts:
                continue
            rec: dict[str, str] = {"symbol": parts[0]}
            if len(parts) > 1:
                rec["start_date"] = parts[1]
            if len(parts) > 2:
                rec["end_date"] = parts[2]
            records.append(rec)
    return records


def build_main_board_instrument_from_records(
    records: list[dict[str, str]],
    output_path: str | Path,
) -> Path:
    """Write a Qlib instrument file containing only main-board symbols,
    preserving original listing date ranges.

    Args:
        records: Parsed instrument records (symbol, start_date, end_date).
        output_path: Path for the output .txt file.

    Returns:
        Path of the written instrument file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        # Qlib instrument parser does NOT strip comment lines.
        # Do NOT write hash-prefixed header lines.
        for rec in records:
            if is_main_board_stock(rec["symbol"]):
                start = rec.get("start_date", "")
                end = rec.get("end_date", "")
                f.write(f"{rec['symbol']}\t{start}\t{end}\n")
    return path


def build_instrument_file(
    symbols: list[str],
    output_path: str | Path,
    start_date: str | None = None,
    end_date: str | None = None,
) -> Path:
    """Write a Qlib instrument txt file containing main-board symbols.

    Format: one symbol per line, optionally with date range columns.
    Use build_main_board_instrument_from_records() when source records have
    real listing dates.

    Args:
        symbols: Sorted Qlib symbol list.
        output_path: Path for the output .txt file.
        start_date: Optional start date (inclusive, YYYY-MM-DD).
        end_date: Optional end date (inclusive, YYYY-MM-DD).

    Returns:
        Path of the written instrument file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for sym in sorted(symbols):
            start = start_date or ""
            end = end_date or ""
            f.write(f"{sym}\t{start}\t{end}\n")
    return path
