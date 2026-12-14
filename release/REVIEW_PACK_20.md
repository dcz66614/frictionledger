# REVIEW_PACK_20.md — P050 FrictionLedger T011 review pack 20/22

## FILE: tests/unit/test_sensitivity.py LINES 1-277 FILE_SHA256 0e59fcaedf483c544765728c553b4e80a5b0953aa2060b00d10af87b8336ba15 FILE_BYTES 10078

```text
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
```

## FILE: tests/unit/test_stops.py LINES 1-400 FILE_SHA256 6ca9591c26da46611b737b5268f300515ee073c2314270f316d82bc9f53f8dd0 FILE_BYTES 16699

```text
"""P050-T005 stop-anchor tests.

Anchored to PROJECT_BOOK §6.6 (anchors, trigger formula, trigger/fill
separation) and §8.3 (FL-D: LONG, entry mid 100, QUOTE_WIDTH 20 bps,
slippage 5 bps, stop 1% -> entry fill 100.15, ENTRY_MID trigger 99.00,
ENTRY_FILL trigger 99.1485). Golden inputs FL-F/FL-G carry the §8.3
trigger expectations; the full stop ledgers below are hand-derived
from §6.2-§6.6 (exit-at-stop costs charged on the trigger mid, exit
commission on the exit-at-stop fill, §6.4 HALF_UP currency rounding).

Trigger (``stop_trigger_mid``, mid terms) and simulated execution
price (``exit_fill_price``) are asserted as independent fields
throughout: the trigger never uses exit-leg costs, and the net P&L at
stop charges the full entry and exit-at-stop costs.
"""

import dataclasses
import json
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.core.ledger import calculate_trade, compare_spread_conventions
from frictionledger.core.stops import calculate_stop
from frictionledger.models import (
    CommissionSchedule,
    LegInput,
    Side,
    SpreadConvention,
    StopAnchor,
    StopRule,
)
from frictionledger.validation import InvalidInputError, parse_trade

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"
GOLDEN = ROOT / "tests" / "golden"

D = Decimal


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _fl_d_stop():
    """examples/FL-D-stop.json: §8.3 trade, ENTRY_MID stop at 1%."""
    return parse_trade(_load_json(EXAMPLES / "FL-D-stop.json"))


def _golden_trade(golden_id: str):
    return parse_trade(_load_json(GOLDEN / f"{golden_id}.json")["input"])


def _rule(loss_pct="0.01", anchor=StopAnchor.ENTRY_MID) -> StopRule:
    return StopRule(loss_pct=D(loss_pct), anchor=anchor)


def _schedule(fixed="0", per_unit="0", notional="0", minimum="0") -> CommissionSchedule:
    return CommissionSchedule(
        fixed_per_order=D(fixed),
        per_unit=D(per_unit),
        notional_rate=D(notional),
        minimum=D(minimum),
    )


# --- §8.3 FL-D / golden FL-F, FL-G ---------------------------------------


def test_fl_d_entry_mid_full_stop_ledger():
    stop = calculate_stop(_fl_d_stop(), _rule())
    assert stop.anchor is StopAnchor.ENTRY_MID
    assert stop.anchor_price == D("100")
    assert stop.stop_trigger_mid == D("99.00")
    # Exit repriced at the trigger mid: 99 * (1 - 0.0015) = 98.8515.
    assert stop.exit_fill_price == D("98.8515")
    assert stop.exit_spread_cost == D("0.99")  # 10 * 99 * 10 / 10000
    assert stop.exit_slippage_cost == D("0.495")  # 10 * 99 * 5 / 10000
    assert stop.exit_rounding_cost == D("0")
    # 0.0005 * (10 * 98.8515) = 0.4942575 -> 0.49 (§6.4 HALF_UP).
    assert stop.exit_commission == D("0.49")
    # gross -10.00; entry costs 1.00+0.50+0.50; exit-at-stop 0.99+0.495+0.49.
    assert stop.net_pnl_at_stop == D("-13.975")


def test_fl_d_entry_fill_full_stop_ledger():
    stop = calculate_stop(_fl_d_stop(), _rule(anchor=StopAnchor.ENTRY_FILL))
    assert stop.anchor is StopAnchor.ENTRY_FILL
    assert stop.anchor_price == D("100.15")  # entry fill incl. entry costs
    assert stop.stop_trigger_mid == D("99.1485")  # 100.15 * 0.99
    # 99.1485 * (1 - 0.0015) = 98.99977725.
    assert stop.exit_fill_price == D("98.99977725")
    assert stop.exit_spread_cost == D("0.991485")
    assert stop.exit_slippage_cost == D("0.4957425")
    assert stop.exit_rounding_cost == D("0")
    # 0.0005 * (10 * 98.99977725) = 0.494998... -> 0.49.
    assert stop.exit_commission == D("0.49")
    # gross 10 * (99.1485 - 100) = -8.515; entry 2.00; exit 1.9772275.
    assert stop.net_pnl_at_stop == D("-12.4922275")


@pytest.mark.parametrize("golden_id", ["FL-F", "FL-G"])
def test_golden_stop_triggers_match_section_8_3(golden_id):
    golden = _load_json(GOLDEN / f"{golden_id}.json")
    trade = parse_trade(golden["input"])
    ledger = calculate_trade(trade)
    assert ledger.entry_ledger.fill_price == D(golden["expected"]["entry_fill"])
    assert ledger.stop_ledger is not None
    assert ledger.stop_ledger.stop_trigger_mid == D(golden["expected"]["stop_trigger_mid"])
    # calculate_stop agrees with the ledger wiring.
    assert calculate_stop(trade, trade.stop) == ledger.stop_ledger


def test_calculate_trade_fills_stop_ledger_and_none_without_rule():
    ledger = calculate_trade(_fl_d_stop())
    assert ledger.stop_ledger is not None
    assert ledger.stop_ledger.stop_trigger_mid == D("99.00")
    no_stop = dataclasses.replace(_fl_d_stop(), stop=None)
    assert calculate_trade(no_stop).stop_ledger is None
    # The standalone API works without a stop on the trade.
    assert calculate_stop(no_stop, _rule()).stop_trigger_mid == D("99.00")


# --- trigger/fill separation (§6.6 boundaries) ----------------------------


def test_trigger_and_exit_fill_are_independent_fields():
    stop = calculate_stop(_fl_d_stop(), _rule())
    assert stop.exit_fill_price != stop.stop_trigger_mid
    assert stop.exit_fill_price < stop.stop_trigger_mid  # LONG exit SELL below mid


def test_entry_mid_trigger_invariant_to_entry_costs_but_net_moves():
    base = calculate_stop(_fl_d_stop(), _rule())
    wider = dataclasses.replace(
        _fl_d_stop(), entry=LegInput(D("100"), D("40"), D("5"))
    )
    moved = calculate_stop(wider, _rule())
    assert moved.anchor_price == D("100")
    assert moved.stop_trigger_mid == base.stop_trigger_mid == D("99.00")
    # Entry spread cost doubles (1.00 -> 2.00); net worsens by exactly 1.00.
    assert moved.net_pnl_at_stop == D("-14.975")
    assert moved.net_pnl_at_stop == base.net_pnl_at_stop - D("1.00")


def test_entry_fill_trigger_moves_with_entry_fill():
    base = calculate_stop(_fl_d_stop(), _rule(anchor=StopAnchor.ENTRY_FILL))
    wider = dataclasses.replace(
        _fl_d_stop(), entry=LegInput(D("100"), D("40"), D("5"))
    )
    moved = calculate_stop(wider, _rule(anchor=StopAnchor.ENTRY_FILL))
    assert moved.anchor_price == D("100.25")  # h=20 bps -> fill 100.25
    assert moved.stop_trigger_mid == D("99.2475")  # 100.25 * 0.99
    assert moved.stop_trigger_mid != base.stop_trigger_mid


def test_trigger_ignores_exit_commission_and_exit_price_costs():
    base = calculate_stop(_fl_d_stop(), _rule())
    pricier_fee = dataclasses.replace(
        _fl_d_stop(), commission_exit=_schedule(fixed="5", notional="0.0005")
    )
    moved = calculate_stop(pricier_fee, _rule())
    assert moved.stop_trigger_mid == base.stop_trigger_mid
    assert moved.exit_fill_price == base.exit_fill_price  # fee does not move the fill
    assert moved.exit_commission == D("5.49")  # 5 + 0.4942575 -> 5.49
    assert moved.net_pnl_at_stop == D("-18.975")

    wider_exit = dataclasses.replace(
        _fl_d_stop(), exit=LegInput(D("100"), D("60"), D("25"))
    )
    moved_exit = calculate_stop(wider_exit, _rule())
    assert moved_exit.stop_trigger_mid == base.stop_trigger_mid
    assert moved_exit.exit_fill_price != base.exit_fill_price
    assert moved_exit.net_pnl_at_stop != base.net_pnl_at_stop


def test_zero_exit_costs_make_fill_equal_trigger():
    free_exit = dataclasses.replace(
        _fl_d_stop(),
        exit=LegInput(D("100"), D("0"), D("0")),
        commission_exit=_schedule(),
    )
    stop = calculate_stop(free_exit, _rule())
    assert stop.exit_fill_price == stop.stop_trigger_mid == D("99.00")
    assert stop.exit_spread_cost == D("0")
    assert stop.exit_slippage_cost == D("0")
    assert stop.exit_commission == D("0.00")
    assert stop.net_pnl_at_stop == D("-12.00")  # gross -10, entry costs 2.00


def test_zero_loss_pct_trigger_equals_anchor():
    mid_stop = calculate_stop(_fl_d_stop(), _rule(loss_pct="0"))
    assert mid_stop.stop_trigger_mid == mid_stop.anchor_price == D("100")
    # Immediate exit at the entry mid reproduces the flat FL-A net.
    assert mid_stop.exit_fill_price == D("99.85")
    assert mid_stop.net_pnl_at_stop == D("-4.00")

    fill_stop = calculate_stop(
        _fl_d_stop(), _rule(loss_pct="0", anchor=StopAnchor.ENTRY_FILL)
    )
    assert fill_stop.stop_trigger_mid == fill_stop.anchor_price == D("100.15")
    # gross +1.50; entry 2.00; exit 1.0015 + 0.50075 + 0.50.
    assert fill_stop.exit_fill_price == D("99.999775")
    assert fill_stop.net_pnl_at_stop == D("-2.50225")


# --- SHORT mirror ----------------------------------------------------------


def test_short_mirror_triggers_above_anchor():
    short = dataclasses.replace(_fl_d_stop(), side=Side.SHORT)
    mid_stop = calculate_stop(short, _rule())
    assert mid_stop.anchor_price == D("100")
    assert mid_stop.stop_trigger_mid == D("101.00")  # 100 * (1 + 0.01)
    assert mid_stop.stop_trigger_mid > mid_stop.anchor_price
    assert mid_stop.exit_fill_price == D("101.1515")  # BUY above the trigger mid
    assert mid_stop.exit_fill_price > mid_stop.stop_trigger_mid
    assert mid_stop.exit_spread_cost == D("1.01")
    assert mid_stop.exit_slippage_cost == D("0.505")
    assert mid_stop.exit_commission == D("0.51")  # 0.5057575 -> 0.51
    # gross -10.00; entry 2.00 (fill 99.85); exit 1.01+0.505+0.51.
    assert mid_stop.net_pnl_at_stop == D("-14.025")

    fill_stop = calculate_stop(short, _rule(anchor=StopAnchor.ENTRY_FILL))
    assert fill_stop.anchor_price == D("99.85")  # SHORT entry SELL fill
    assert fill_stop.stop_trigger_mid == D("100.8485")  # 99.85 * 1.01
    assert fill_stop.exit_fill_price == D("100.99977275")
    assert fill_stop.net_pnl_at_stop == D("-12.4977275")


# --- conventions, tick rounding, scaling -----------------------------------


def test_per_fill_adverse_entry_fill_anchor():
    trade = dataclasses.replace(
        _fl_d_stop(), spread_convention=SpreadConvention.PER_FILL_ADVERSE
    )
    stop = calculate_stop(trade, _rule(anchor=StopAnchor.ENTRY_FILL))
    assert stop.anchor_price == D("100.25")  # §8.2 fill
    assert stop.stop_trigger_mid == D("99.2475")
    assert stop.exit_fill_price == D("98.99938125")  # 99.2475 * (1 - 0.0025)
    # gross -7.525; entry 2.00+0.50+0.50; exit 1.98495+0.4962375+0.49.
    assert stop.net_pnl_at_stop == D("-13.4961875")
    mid_stop = calculate_stop(trade, _rule())
    assert mid_stop.stop_trigger_mid == D("99.00")  # ENTRY_MID ignores convention


def test_compare_conventions_carries_per_convention_stop():
    comparison = compare_spread_conventions(_fl_d_stop())
    assert comparison.quote_width.stop_ledger.stop_trigger_mid == D("99.00")
    assert comparison.per_fill_adverse.stop_ledger.stop_trigger_mid == D("99.00")


def test_tick_rounding_in_entry_anchor_and_exit_fill():
    # Entry raw 100.13 (h=10, l=3) rounds BUY up to 100.15 on tick 0.05;
    # the ENTRY_FILL anchor is the rounded fill, not the raw fill.
    trade = dataclasses.replace(
        _fl_d_stop(),
        entry=LegInput(D("100"), D("20"), D("3")),
        exit=LegInput(D("100"), D("20"), D("3")),
        tick_size=D("0.05"),
    )
    stop = calculate_stop(trade, _rule(anchor=StopAnchor.ENTRY_FILL))
    assert stop.anchor_price == D("100.15")
    assert stop.stop_trigger_mid == D("99.1485")
    # Exit raw 99.1485 * (1 - 0.0013) = 99.01960695, SELL floor -> 99.00.
    assert stop.exit_fill_price == D("99.00")
    assert stop.exit_spread_cost == D("0.991485")
    assert stop.exit_slippage_cost == D("0.2974455")
    assert stop.exit_rounding_cost == D("0.1960695")  # booked separately (§6.3)
    assert stop.exit_commission == D("0.50")  # 0.495 -> HALF_UP 0.50
    # gross -8.515; entry 1.00+0.30+0.20+0.50; exit 1.985.
    assert stop.net_pnl_at_stop == D("-12.50")
    # The ledger's entry fill (with the same rounding) is the anchor.
    ledger = calculate_trade(
        dataclasses.replace(trade, stop=_rule(anchor=StopAnchor.ENTRY_FILL))
    )
    assert ledger.entry_ledger.fill_price == stop.anchor_price


def test_multiplier_scales_stop_net():
    trade = dataclasses.replace(_fl_d_stop(), multiplier=D("2"))
    stop = calculate_stop(trade, _rule())
    assert stop.stop_trigger_mid == D("99.00")
    assert stop.exit_fill_price == D("98.8515")
    assert stop.exit_spread_cost == D("1.98")
    assert stop.exit_slippage_cost == D("0.99")
    assert stop.exit_commission == D("0.99")  # 0.988515 -> 0.99
    # gross -20; entry 2.00+1.00+1.00; exit 1.98+0.99+0.99.
    assert stop.net_pnl_at_stop == D("-27.96")


def test_injected_fee_flows_into_stop_net_via_ledger():
    def flat_fee(schedule, quantity, multiplier, fill_price, currency_decimals):
        return D("0.50")

    ledger = calculate_trade(_fl_d_stop(), fee_fn=flat_fee)
    # Same as the default-path FL-D stop here (both fees are 0.50/0.49 by
    # schedule, but the injected exit fee is 0.50): net moves by -0.01.
    assert ledger.stop_ledger.exit_commission == D("0.50")
    assert ledger.stop_ledger.net_pnl_at_stop == D("-13.985")


# --- conservation identity over samples ------------------------------------


def _sample_trades():
    base = _fl_d_stop()
    return [
        base,
        dataclasses.replace(base, side=Side.SHORT),
        dataclasses.replace(base, spread_convention=SpreadConvention.PER_FILL_ADVERSE),
        dataclasses.replace(base, tick_size=D("0.05")),
        dataclasses.replace(
            base,
            quantity=D("3.5"),
            multiplier=D("5"),
            entry=LegInput(D("250.25"), D("12"), D("3")),
            exit=LegInput(D("240"), D("18"), D("9")),
            commission_entry=_schedule(fixed="1", per_unit="0.01", notional="0.0005", minimum="2.50"),
            commission_exit=_schedule(fixed="0.50", per_unit="0.02", notional="0.0003", minimum="1.75"),
        ),
        dataclasses.replace(
            base,
            side=Side.SHORT,
            entry=LegInput(D("0.5"), D("100"), D("50")),
            exit=LegInput(D("0.75"), D("80"), D("40")),
        ),
    ]


@pytest.mark.parametrize("anchor", [StopAnchor.ENTRY_MID, StopAnchor.ENTRY_FILL])
@pytest.mark.parametrize("trade", _sample_trades(), ids=lambda t: t.side.value + "-" + t.spread_convention.value)
def test_net_at_stop_charges_full_entry_and_exit_costs(trade, anchor):
    rule = _rule(loss_pct="0.023", anchor=anchor)
    stop = calculate_stop(trade, rule)
    ledger = calculate_trade(dataclasses.replace(trade, stop=rule))
    entry = ledger.entry_ledger
    gross_at_stop = (
        D(trade.side.d) * trade.quantity * trade.multiplier
        * (stop.stop_trigger_mid - trade.entry.mid_price)
    )
    entry_total = entry.spread_cost + entry.slippage_cost + entry.rounding_cost + entry.commission
    exit_total = (
        stop.exit_spread_cost + stop.exit_slippage_cost
        + stop.exit_rounding_cost + stop.exit_commission
    )
    assert stop.net_pnl_at_stop == gross_at_stop - entry_total - exit_total
    assert ledger.stop_ledger == stop
    # Trigger formula and anchor definitions (§6.6).
    expected_anchor = (
        trade.entry.mid_price if anchor is StopAnchor.ENTRY_MID else entry.fill_price
    )
    assert stop.anchor_price == expected_anchor
    assert stop.stop_trigger_mid == expected_anchor * (1 - D(trade.side.d) * rule.loss_pct)
    assert stop.exit_fill_price > 0
    assert stop.exit_spread_cost >= 0
    assert stop.exit_slippage_cost >= 0
    assert stop.exit_rounding_cost >= 0


def test_stop_numeric_fields_are_decimal():
    stop = calculate_stop(_fl_d_stop(), _rule())
    values = [
        stop.anchor_price, stop.stop_trigger_mid, stop.exit_fill_price,
        stop.exit_spread_cost, stop.exit_slippage_cost,
        stop.exit_rounding_cost, stop.exit_commission, stop.net_pnl_at_stop,
    ]
    assert all(isinstance(v, Decimal) for v in values)


# --- invalid rules ----------------------------------------------------------


@pytest.mark.parametrize("loss_pct", ["-0.01", "0.51", "1"])
def test_loss_pct_out_of_range_rejected(loss_pct):
    with pytest.raises(InvalidInputError):
        calculate_stop(_fl_d_stop(), _rule(loss_pct=loss_pct))


def test_loss_pct_bounds_accepted():
    assert calculate_stop(_fl_d_stop(), _rule(loss_pct="0")).stop_trigger_mid == D("100")
    half = calculate_stop(_fl_d_stop(), _rule(loss_pct="0.5"))
    assert half.stop_trigger_mid == D("50.00")
    assert half.exit_fill_price == D("49.925")


def test_non_decimal_rule_rejected():
    with pytest.raises(InvalidInputError):
        calculate_stop(_fl_d_stop(), StopRule(loss_pct=0.01, anchor=StopAnchor.ENTRY_MID))
    with pytest.raises(InvalidInputError):
        calculate_stop(_fl_d_stop(), StopRule(loss_pct=D("0.01"), anchor="ENTRY_MID"))


def test_invalid_trade_rejected_by_calculate_stop():
    bad = dataclasses.replace(_fl_d_stop(), quantity=D("0"))
    with pytest.raises(InvalidInputError):
        calculate_stop(bad, _rule())
```
