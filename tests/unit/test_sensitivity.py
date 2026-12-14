"""P050-T009 sensitivity-matrix and waterfall tests.

Anchored to PROJECT_BOOK §3.1 FR11, §5.1 (cost waterfall and the
sensitivity figure), §6.5 conservation and §8.1/§8.2 (FL-A nets
-4.00 under QUOTE_WIDTH, -6.00 under PER_FILL_ADVERSE), and the
P050-T009 completion definition: every scenario result is
recomputable through the core API.
"""

import csv
import dataclasses
import io
import json
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.core.ledger import calculate_trade
from frictionledger.core.sensitivity import (
    DEFAULT_SLIPPAGE_BPS,
    DEFAULT_SPREAD_BPS,
    MAX_SENSITIVITY_AXIS,
    sensitivity_csv_text,
    sensitivity_matrix,
    waterfall_data,
)
from frictionledger.models import LegInput, SpreadConvention
from frictionledger.validation import InvalidInputError, parse_trade

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"

D = Decimal


def _fl_a():
    return parse_trade(json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8")))


def _recompute(trade, spread, slippage):
    """Independent cell recomputation through the public core API."""
    scenario = dataclasses.replace(
        trade,
        entry=LegInput(
            mid_price=trade.entry.mid_price, spread_bps=spread, slippage_bps=slippage
        ),
        exit=LegInput(
            mid_price=trade.exit.mid_price, spread_bps=spread, slippage_bps=slippage
        ),
    )
    return calculate_trade(scenario)


# --- sensitivity matrix --------------------------------------------------------


def test_fl_a_default_grid_cell_20_5_nets_minus_4():
    matrix = sensitivity_matrix(_fl_a(), DEFAULT_SPREAD_BPS, DEFAULT_SLIPPAGE_BPS)
    cell = matrix.cell_at(D(20), D(5))
    # §8.1: the (20, 5) scenario is FL-A itself.
    assert cell.net_pnl == D("-4")
    assert cell.total_friction == D("4")
    assert cell.friction_bps == D("40")
    assert cell.gross_pnl == D("0")
    assert matrix.trade_id == "FL-A"
    assert matrix.spread_convention is SpreadConvention.QUOTE_WIDTH


def test_every_cell_matches_direct_core_recomputation():
    trade = _fl_a()
    spreads = [D(0), D(7), D(20), D(55)]
    slippages = [D(0), D(3), D(5), D(17)]
    matrix = sensitivity_matrix(trade, spreads, slippages)
    assert len(matrix.cells) == 16
    for cell in matrix.cells:
        expected = _recompute(trade, cell.spread_bps, cell.slippage_bps)
        assert cell.total_friction == expected.total_friction
        assert cell.net_pnl == expected.net_pnl
        assert cell.friction_bps == expected.friction_bps
        assert cell.gross_pnl == expected.gross_pnl


def test_both_legs_replaced_and_other_parameters_kept():
    # Asymmetric legs: the grid value must land on BOTH legs, while
    # mids and commissions stay as traded.
    trade = dataclasses.replace(
        _fl_a(),
        entry=LegInput(mid_price=D("100"), spread_bps=D("20"), slippage_bps=D("5")),
        exit=LegInput(mid_price=D("110"), spread_bps=D("40"), slippage_bps=D("9")),
    )
    matrix = sensitivity_matrix(trade, [D(10)], [D(2)])
    cell = matrix.cells[0]
    expected = _recompute(trade, D(10), D(2))
    assert cell.net_pnl == expected.net_pnl
    assert cell.gross_pnl == D("100")  # mids untouched: 10 * (110 - 100)


def test_convention_is_preserved_per_fill_cell_nets_minus_6():
    trade = dataclasses.replace(
        _fl_a(), spread_convention=SpreadConvention.PER_FILL_ADVERSE
    )
    matrix = sensitivity_matrix(trade, [D(20)], [D(5)])
    assert matrix.spread_convention is SpreadConvention.PER_FILL_ADVERSE
    assert matrix.cells[0].net_pnl == D("-6")  # §8.2


def test_input_order_is_the_output_order_and_repeatable():
    spreads = [D(40), D(0), D(20)]
    slippages = [D(5), D(0)]
    first = sensitivity_matrix(_fl_a(), spreads, slippages)
    second = sensitivity_matrix(_fl_a(), spreads, slippages)
    assert first == second  # deterministic, dataclass equality
    assert first.spread_bps_values == tuple(spreads)
    assert first.slippage_bps_values == tuple(slippages)
    # Row-major: slippage rows in input order, spread columns in input order.
    assert [(c.spread_bps, c.slippage_bps) for c in first.cells] == [
        (D(40), D(5)),
        (D(0), D(5)),
        (D(20), D(5)),
        (D(40), D(0)),
        (D(0), D(0)),
        (D(20), D(0)),
    ]
    grid = first.net_pnl_grid()
    assert len(grid) == 2 and all(len(row) == 3 for row in grid)
    assert grid[0][2] == D("-4")  # slippage 5 row, spread 20 column


def test_string_and_int_axis_values_are_accepted():
    matrix = sensitivity_matrix(_fl_a(), ["20", 0], ["5"])
    assert matrix.spread_bps_values == (D("20"), D("0"))
    assert matrix.cell_at(D(20), D(5)).net_pnl == D("-4")


def test_zero_cost_cell_keeps_only_commission():
    matrix = sensitivity_matrix(_fl_a(), [D(0)], [D(0)])
    cell = matrix.cells[0]
    # No spread/slippage: fills equal mids, commission is 0.50 per leg.
    assert cell.total_friction == D("1")
    assert cell.net_pnl == D("-1")


def test_axis_longer_than_limit_is_rejected():
    too_many = [D(i) for i in range(MAX_SENSITIVITY_AXIS + 1)]
    with pytest.raises(InvalidInputError):
        sensitivity_matrix(_fl_a(), too_many, [D(0)])
    with pytest.raises(InvalidInputError):
        sensitivity_matrix(_fl_a(), [D(0)], too_many)


def test_axis_at_limit_is_accepted():
    axis = [D(i) for i in range(MAX_SENSITIVITY_AXIS)]
    matrix = sensitivity_matrix(_fl_a(), axis, [D(0)])
    assert len(matrix.cells) == MAX_SENSITIVITY_AXIS


def test_empty_negative_and_float_axes_are_rejected():
    with pytest.raises(InvalidInputError):
        sensitivity_matrix(_fl_a(), [], [D(0)])
    with pytest.raises(InvalidInputError):
        sensitivity_matrix(_fl_a(), [D(0)], [])
    with pytest.raises(InvalidInputError):
        sensitivity_matrix(_fl_a(), [D("-1")], [D(0)])
    with pytest.raises(InvalidInputError):
        sensitivity_matrix(_fl_a(), [20.0], [D(0)])  # float: never authoritative


def test_cell_driving_fill_non_positive_is_rejected():
    # QUOTE_WIDTH 30000 bps -> 15000 per fill: adverse rate >= 1 (§6.2).
    with pytest.raises(InvalidInputError):
        sensitivity_matrix(_fl_a(), [D(30000)], [D(0)])


def test_cell_at_unknown_pair_raises_key_error():
    matrix = sensitivity_matrix(_fl_a(), [D(20)], [D(5)])
    with pytest.raises(KeyError):
        matrix.cell_at(D(21), D(5))


# --- waterfall -----------------------------------------------------------------


def test_waterfall_fl_a_steps_and_conservation():
    ledger = calculate_trade(_fl_a())
    data = waterfall_data(ledger)
    assert [item.label for item in data.items] == [
        "Gross P&L",
        "Entry spread",
        "Exit spread",
        "Entry slippage",
        "Exit slippage",
        "Tick rounding (both legs)",
        "Entry commission",
        "Exit commission",
        "Net P&L",
    ]
    assert [item.value for item in data.items] == [
        D("0"),
        D("-1"),
        D("-1"),
        D("-0.5"),
        D("-0.5"),
        D("0"),
        D("-0.5"),
        D("-0.5"),
        D("-4"),
    ]
    assert [item.measure for item in data.items] == [
        "absolute",
        *["relative"] * 7,
        "total",
    ]
    steps = [item for item in data.items if item.measure == "relative"]
    assert sum((item.value for item in steps), D(0)) == -data.total_friction
    assert data.gross_pnl + sum((item.value for item in steps), D(0)) == data.net_pnl
    assert steps[-1].cumulative == data.net_pnl
    assert data.trade_id == "FL-A"
    assert data.spread_convention is SpreadConvention.QUOTE_WIDTH


def test_waterfall_combines_tick_rounding_from_both_legs():
    trade = dataclasses.replace(_fl_a(), tick_size=D("0.1"))
    ledger = calculate_trade(trade)
    assert ledger.entry_ledger.rounding_cost > 0
    assert ledger.exit_ledger.rounding_cost > 0
    data = waterfall_data(ledger)
    rounding = next(
        item for item in data.items if item.label == "Tick rounding (both legs)"
    )
    assert rounding.value == -(
        ledger.entry_ledger.rounding_cost + ledger.exit_ledger.rounding_cost
    )
    steps = [item for item in data.items if item.measure == "relative"]
    assert data.gross_pnl + sum((item.value for item in steps), D(0)) == data.net_pnl


def test_waterfall_conservation_for_short_and_rising_market():
    short = parse_trade(json.loads((EXAMPLES / "FL-B.json").read_text(encoding="utf-8")))
    rising = dataclasses.replace(
        _fl_a(),
        exit=LegInput(mid_price=D("110"), spread_bps=D("20"), slippage_bps=D("5")),
    )
    for trade in (short, rising):
        ledger = calculate_trade(trade)
        data = waterfall_data(ledger)
        steps = [item for item in data.items if item.measure == "relative"]
        assert all(item.value <= 0 for item in steps)  # costs never help
        assert data.gross_pnl - data.net_pnl == data.total_friction
        assert data.gross_pnl + sum((i.value for i in steps), D(0)) == data.net_pnl


# --- export view ---------------------------------------------------------------


def test_sensitivity_csv_carries_convention_and_exact_values():
    matrix = sensitivity_matrix(_fl_a(), DEFAULT_SPREAD_BPS, DEFAULT_SLIPPAGE_BPS)
    rows = list(csv.DictReader(io.StringIO(sensitivity_csv_text(matrix))))
    assert len(rows) == 20
    assert {row["spread_convention"] for row in rows} == {"QUOTE_WIDTH"}
    assert {row["trade_id"] for row in rows} == {"FL-A"}
    target = next(
        row for row in rows if row["spread_bps"] == "20" and row["slippage_bps"] == "5"
    )
    assert D(target["net_pnl"]) == D("-4")
    assert D(target["total_friction"]) == D("4")
    assert D(target["friction_bps"]) == D("40")


def test_sensitivity_source_delegates_to_core_api():
    source = (
        ROOT / "src" / "frictionledger" / "core" / "sensitivity.py"
    ).read_text(encoding="utf-8")
    assert "calculate_trade" in source
    # No bps-denominator pricing arithmetic is re-implemented here.
    assert "10000" not in source
    assert "compute_leg_price" not in source
