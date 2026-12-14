"""Per-leg ledger CSV export for FrictionLedger (P050-T006).

Implements the §7.2 ``export_ledger_csv(report, path)`` API: one row per
execution leg (entry then exit for every trade), fixed header, every
``Decimal`` rendered with ``json_io.decimal_str`` so CSV and JSON outputs
agree digit for digit. Writes go through the same atomic temp-file +
``os.replace`` path as the JSON export.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

from ..models import BatchReport, LegLedger
from .json_io import atomic_write_text, decimal_str

CSV_HEADER = (
    "trade_id",
    "leg",
    "order_side",
    "mid_price",
    "spread_per_fill_bps",
    "spread_cost",
    "slippage_cost",
    "rounding_cost",
    "fill_price",
    "commission",
    "spread_convention",
    # §7.2: every output row carries the calculation version (F11).
    "calculation_version",
)


def _leg_row(
    trade_id: str, leg_name: str, leg: LegLedger, convention: str, version: str
) -> list[str]:
    return [
        trade_id,
        leg_name,
        leg.order_side.value,
        decimal_str(leg.mid_price),
        decimal_str(leg.spread_per_fill_bps),
        decimal_str(leg.spread_cost),
        decimal_str(leg.slippage_cost),
        decimal_str(leg.rounding_cost),
        decimal_str(leg.fill_price),
        decimal_str(leg.commission),
        convention,
        version,
    ]


def ledger_csv_text(report: BatchReport) -> str:
    """Render the per-leg ledger CSV text (header + two rows per trade)."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_HEADER)
    for row in report.rows:
        convention = row.spread_convention.value
        version = row.calculation_version
        writer.writerow(_leg_row(row.trade_id, "entry", row.entry_ledger, convention, version))
        writer.writerow(_leg_row(row.trade_id, "exit", row.exit_ledger, convention, version))
    return buffer.getvalue()


def export_ledger_csv(report: BatchReport, path: str | Path) -> None:
    """Write the per-leg ledger CSV atomically (§7.2)."""
    atomic_write_text(path, ledger_csv_text(report))


__all__ = ["CSV_HEADER", "export_ledger_csv", "ledger_csv_text"]
