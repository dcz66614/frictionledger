"""Batch pipeline end-to-end tests (P050-T010, FR09/FR10, V03/V13).

Full chain on ``examples/batch-100.json``: load -> calculate_batch ->
export JSON + CSV -> re-read both artifacts and prove they agree with
the in-memory report digit for digit (Decimal equality, per-row
conservation ``gross - net == total_friction``).
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.io import (
    calculate_batch,
    export_ledger_csv,
    export_report_json,
    load_batch_json,
    load_report_json,
)
from frictionledger.models import MAX_BATCH_TRADES, Side
from frictionledger.validation import InvalidInputError, parse_batch

REPO_ROOT = Path(__file__).resolve().parents[2]
BATCH_100 = REPO_ROOT / "examples" / "batch-100.json"


@pytest.fixture(scope="module")
def batch_report():
    trades = load_batch_json(BATCH_100)
    return trades, calculate_batch(trades)


def test_fr09_batch100_loads_and_calculates(batch_report) -> None:
    trades, report = batch_report
    assert len(trades) == 100
    assert report.trade_count == 100
    assert len(report.rows) == 100
    # The synthetic batch exercises both directions (FR01 at batch scale).
    sides = {trade.side for trade in trades}
    assert sides == {Side.LONG, Side.SHORT}


def test_v03_batch100_conservation_every_row(batch_report) -> None:
    _, report = batch_report
    for row in report.rows:
        assert row.gross_pnl - row.net_pnl == row.total_friction, row.trade_id
        leg_sum = (
            row.entry_ledger.spread_cost
            + row.exit_ledger.spread_cost
            + row.entry_ledger.slippage_cost
            + row.exit_ledger.slippage_cost
            + row.entry_ledger.rounding_cost
            + row.exit_ledger.rounding_cost
            + row.entry_ledger.commission
            + row.exit_ledger.commission
        )
        assert leg_sum == row.total_friction, row.trade_id
    totals = report.totals
    assert totals.gross_pnl - totals.net_pnl == totals.total_friction
    assert totals.gross_pnl == sum((r.gross_pnl for r in report.rows), Decimal(0))
    assert totals.total_friction == sum(
        (r.total_friction for r in report.rows), Decimal(0)
    )
    assert totals.net_pnl == sum((r.net_pnl for r in report.rows), Decimal(0))


def test_fr10_batch100_json_export_reread_identical(batch_report, tmp_path: Path) -> None:
    _, report = batch_report
    out = tmp_path / "report.json"
    export_report_json(report, out)
    reread = load_report_json(out)
    assert reread == report


def test_fr10_batch100_csv_export_reread_consistent(batch_report, tmp_path: Path) -> None:
    _, report = batch_report
    out = tmp_path / "ledger.csv"
    export_ledger_csv(report, out)
    rows = list(csv.DictReader(io.StringIO(out.read_text(encoding="utf-8"))))
    assert len(rows) == 200

    by_trade: dict[str, dict[str, dict[str, str]]] = {}
    for row in rows:
        by_trade.setdefault(row["trade_id"], {})[row["leg"]] = row
    assert set(by_trade) == {row.trade_id for row in report.rows}

    for ledger in report.rows:
        legs = by_trade[ledger.trade_id]
        assert set(legs) == {"entry", "exit"}
        csv_friction = sum(
            Decimal(legs[leg][field])
            for leg in ("entry", "exit")
            for field in ("spread_cost", "slippage_cost", "rounding_cost", "commission")
        )
        assert csv_friction == ledger.total_friction, ledger.trade_id
        for leg_name, leg in (
            ("entry", ledger.entry_ledger),
            ("exit", ledger.exit_ledger),
        ):
            assert Decimal(legs[leg_name]["fill_price"]) == leg.fill_price
            assert legs[leg_name]["order_side"] == leg.order_side.value
            assert legs[leg_name]["spread_convention"] == ledger.spread_convention.value


def test_fr10_batch100_exports_byte_deterministic(batch_report, tmp_path: Path) -> None:
    _, report = batch_report
    first_json, second_json = tmp_path / "a.json", tmp_path / "b.json"
    first_csv, second_csv = tmp_path / "a.csv", tmp_path / "b.csv"
    export_report_json(report, first_json)
    export_report_json(report, second_json)
    export_ledger_csv(report, first_csv)
    export_ledger_csv(report, second_csv)
    assert first_json.read_bytes() == second_json.read_bytes()
    assert first_csv.read_bytes() == second_csv.read_bytes()


def _minimal_trade(trade_id: str) -> dict:
    return {
        "schema": "frictionledger.trade/v1",
        "trade_id": trade_id,
        "currency": "USD",
        "side": "LONG",
        "quantity": "1",
        "multiplier": "1",
        "spread_convention": "QUOTE_WIDTH",
        "entry": {"mid_price": "100", "spread_bps": "10", "slippage_bps": "0"},
        "exit": {"mid_price": "100", "spread_bps": "10", "slippage_bps": "0"},
        "commission_entry": {
            "fixed_per_order": "0",
            "per_unit": "0",
            "notional_rate": "0",
            "minimum": "0",
        },
        "commission_exit": {
            "fixed_per_order": "0",
            "per_unit": "0",
            "notional_rate": "0",
            "minimum": "0",
        },
        "tick_size": "0",
        "currency_decimals": 2,
    }


def test_fr09_batch_limit_10000_accepted_10001_rejected() -> None:
    assert MAX_BATCH_TRADES == 10_000
    at_limit = {
        "schema": "frictionledger.batch/v1",
        "trades": [_minimal_trade(f"L-{i:05d}") for i in range(MAX_BATCH_TRADES)],
    }
    assert len(parse_batch(at_limit)) == MAX_BATCH_TRADES

    over_limit = {
        "schema": "frictionledger.batch/v1",
        "trades": [_minimal_trade(f"L-{i:05d}") for i in range(MAX_BATCH_TRADES + 1)],
    }
    with pytest.raises(InvalidInputError) as excinfo:
        parse_batch(over_limit)
    assert excinfo.value.field == "trades"
