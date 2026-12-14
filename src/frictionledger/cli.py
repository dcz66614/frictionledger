"""Command-line interface for FrictionLedger (P050-T006, PROJECT_BOOK §7.3).

Subcommands::

    python -m frictionledger validate examples/FL-A.json
    python -m frictionledger calculate examples/FL-A.json --out build/FL-A.report.json
    python -m frictionledger batch examples/batch-100.json --csv build/ledger.csv --json build/report.json

Exit codes: 0 on success; 2 on any invalid input or I/O failure, with the
field-level ``INVALID_INPUT: <field>: <reason>`` message on stderr (argparse
usage errors also exit 2). A ``decimal.DecimalException`` escaping the
calculation (e.g. ``InvalidOperation``) is likewise converted to a
structured ``INVALID_INPUT`` line with exit 2, never a traceback
(FIX-T011-1 / F04). Any other internal failure (``RuntimeError`` from a
core invariant guard, ``ArithmeticError``, serialization ``ValueError``)
is converted to a structured ``INTERNAL_ERROR`` line with exit 2, never
a traceback (FIX-T011-6). Validation and calculation live in
``validation.py`` / ``core``; this module only wires files to them through
``io.json_io`` / ``io.csv_export``.
"""

from __future__ import annotations

import argparse
import sys
from decimal import DecimalException

from .io.csv_export import ledger_csv_text
from .io.json_io import (
    CALCULATION_VERSION,
    atomic_write_many,
    calculate_batch,
    decimal_str,
    export_report_json,
    load_batch_json,
    load_trade_json,
    read_json_document,
    report_to_json_text,
)
from .models import SCHEMA_BATCH
from .validation import InvalidInputError, parse_batch, parse_trade


def _cmd_validate(path: str) -> int:
    data = read_json_document(path)
    if isinstance(data, dict) and data.get("schema") == SCHEMA_BATCH:
        trades = parse_batch(data)
        print(f"OK batch trades={len(trades)}")
    else:
        trade = parse_trade(data)
        print(f"OK {trade.trade_id}")
    return 0


def _cmd_calculate(path: str, out: str | None) -> int:
    trade = load_trade_json(path)
    report = calculate_batch([trade])
    row = report.rows[0]
    print(f"trade_id={row.trade_id} spread_convention={row.spread_convention.value}")
    print(f"calculation_version={CALCULATION_VERSION} schema={report.schema}")
    print(
        f"gross_pnl={decimal_str(row.gross_pnl)} "
        f"total_friction={decimal_str(row.total_friction)} "
        f"net_pnl={decimal_str(row.net_pnl)} "
        f"friction_bps={decimal_str(row.friction_bps)}"
    )
    if row.stop_ledger is not None:
        stop = row.stop_ledger
        print(
            f"stop_anchor={stop.anchor.value} "
            f"stop_trigger_mid={decimal_str(stop.stop_trigger_mid)} "
            f"exit_fill_price={decimal_str(stop.exit_fill_price)} "
            f"net_pnl_at_stop={decimal_str(stop.net_pnl_at_stop)}"
        )
    if out is not None:
        export_report_json(report, out)
        print(f"report={out}")
    return 0


def _cmd_batch(path: str, csv_path: str | None, json_path: str | None) -> int:
    trades = load_batch_json(path)
    report = calculate_batch(trades)
    print(f"trades={report.trade_count}")
    print(f"calculation_version={CALCULATION_VERSION} schema={report.schema}")
    print(
        f"gross_pnl={decimal_str(report.totals.gross_pnl)} "
        f"total_friction={decimal_str(report.totals.total_friction)} "
        f"net_pnl={decimal_str(report.totals.net_pnl)}"
    )
    # Both exports are prepared as temp files first and only renamed
    # once every output is ready, so a failed second export cannot
    # leave a half-finished pair behind (F13).
    outputs: list[tuple[str, str]] = []
    if csv_path is not None:
        outputs.append((csv_path, ledger_csv_text(report)))
    if json_path is not None:
        outputs.append((json_path, report_to_json_text(report)))
    if outputs:
        atomic_write_many(outputs)
    if csv_path is not None:
        print(f"csv={csv_path}")
    if json_path is not None:
        print(f"json={json_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="frictionledger")
    sub = parser.add_subparsers(dest="command", required=True)

    validate_parser = sub.add_parser(
        "validate", help="validate a trade or batch JSON file (§7.2 schemas)"
    )
    validate_parser.add_argument("path")

    calculate_parser = sub.add_parser(
        "calculate", help="calculate one trade and print its friction summary"
    )
    calculate_parser.add_argument("path")
    calculate_parser.add_argument(
        "--out", default=None, help="write the frictionledger.report/v1 JSON here"
    )

    batch_parser = sub.add_parser(
        "batch", help="calculate a batch file and export ledger CSV / report JSON"
    )
    batch_parser.add_argument("path")
    batch_parser.add_argument("--csv", default=None, help="write the per-leg ledger CSV here")
    batch_parser.add_argument("--json", default=None, help="write the report JSON here")

    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            return _cmd_validate(args.path)
        if args.command == "calculate":
            return _cmd_calculate(args.path, args.out)
        if args.command == "batch":
            return _cmd_batch(args.path, args.csv, args.json)
    except InvalidInputError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except DecimalException as exc:
        print(
            f"INVALID_INPUT: calculation: decimal operation failed ({exc})",
            file=sys.stderr,
        )
        return 2
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except (RuntimeError, ArithmeticError, ValueError) as exc:
        # Internal-failure fallback (FIX-T011-6): a core invariant
        # guard or serialization bound must reach the user as one
        # structured line with a non-zero exit, never a traceback.
        # InvalidInputError (a ValueError) is handled above.
        print(f"INTERNAL_ERROR: calculation: {exc}", file=sys.stderr)
        return 2
    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
