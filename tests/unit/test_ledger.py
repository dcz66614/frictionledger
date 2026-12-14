"""P050-T003 ledger tests.

Anchored to PROJECT_BOOK §6.5, §8.1 (FL-A), §8.2 (PER_FILL_ADVERSE) and
plan §5.3 conservation. Commission (§6.4) landed in T004: the default
fee is the real ``fees.calculate_fee``, so the full §8.1 table
(friction 4.00 incl. commission 1.00) holds on the default path;
price-side friction is still asserted separately, and the injected-fee
variant is kept as a contract check. T004 re-asserts the full table in
test_fla_full.py.
"""

import dataclasses
import json
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.core.ledger import (
    calculate_batch,
    calculate_trade,
    compare_spread_conventions,
)
from frictionledger.models import LegInput, OrderSide, Side, SpreadConvention
from frictionledger.validation import InvalidInputError, parse_trade

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"

D = Decimal


def _load(name: str):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def _fl_a():
    return parse_trade(_load("FL-A.json"))


def _half_unit_fee(schedule, quantity, multiplier, fill_price, currency_decimals):
    """Stand-in for the §8.1 FL-A commission: 0.50 per leg."""
    return D("0.50")


def _price_side_friction(ledger) -> Decimal:
    return (
        ledger.entry_ledger.spread_cost
        + ledger.exit_ledger.spread_cost
        + ledger.entry_ledger.slippage_cost
        + ledger.exit_ledger.slippage_cost
        + ledger.entry_ledger.rounding_cost
        + ledger.exit_ledger.rounding_cost
    )


def test_fl_a_price_side_matches_section_8_1():
    ledger = calculate_trade(_fl_a())
    assert ledger.entry_ledger.order_side is OrderSide.BUY
    assert ledger.exit_ledger.order_side is OrderSide.SELL
    assert ledger.entry_ledger.fill_price == D("100.15")
    assert ledger.exit_ledger.fill_price == D("99.85")
    assert ledger.entry_ledger.spread_per_fill_bps == D("10")
    assert ledger.entry_ledger.spread_cost == D("1.00")
    assert ledger.exit_ledger.spread_cost == D("1.00")
    assert ledger.entry_ledger.slippage_cost == D("0.50")
    assert ledger.exit_ledger.slippage_cost == D("0.50")
    assert ledger.entry_ledger.rounding_cost == D("0")
    assert ledger.gross_pnl == D("0.00")
    # T004: real §6.4 commission (0.50/leg) on the default path.
    assert ledger.entry_ledger.commission == D("0.50")
    assert ledger.exit_ledger.commission == D("0.50")
    assert _price_side_friction(ledger) == D("3.00")
    assert ledger.total_friction == D("4.00")
    assert ledger.net_pnl == D("-4.00")
    assert ledger.friction_bps == D("40")


def test_fl_a_full_table_with_injected_fee():
    # §8.1 full table: friction 4.00 incl. commission 1.00, 40 bps.
    ledger = calculate_trade(_fl_a(), fee_fn=_half_unit_fee)
    assert ledger.entry_ledger.commission == D("0.50")
    assert ledger.exit_ledger.commission == D("0.50")
    assert ledger.total_friction == D("4.00")
    assert ledger.net_pnl == D("-4.00")
    assert ledger.friction_bps == D("40")


def test_per_fill_adverse_matches_section_8_2():
    trade = parse_trade(_load("FL-C.json"))
    ledger = calculate_trade(trade, fee_fn=_half_unit_fee)
    assert ledger.entry_ledger.fill_price == D("100.25")
    assert ledger.exit_ledger.fill_price == D("99.75")
    assert ledger.entry_ledger.spread_cost + ledger.exit_ledger.spread_cost == D("4.00")
    assert ledger.entry_ledger.slippage_cost + ledger.exit_ledger.slippage_cost == D("1.00")
    assert ledger.gross_pnl == D("0.00")
    assert ledger.total_friction == D("6.00")
    assert ledger.net_pnl == D("-6.00")


def test_fl_b_short_mirrors_fl_a():
    ledger = calculate_trade(parse_trade(_load("FL-B.json")))
    assert ledger.entry_ledger.order_side is OrderSide.SELL
    assert ledger.exit_ledger.order_side is OrderSide.BUY
    assert ledger.entry_ledger.fill_price == D("99.85")  # SELL below mid
    assert ledger.exit_ledger.fill_price == D("100.15")  # BUY above mid
    assert ledger.entry_ledger.spread_cost == D("1.00")
    assert ledger.entry_ledger.slippage_cost == D("0.50")
    assert ledger.gross_pnl == D("0.00")
    assert ledger.net_pnl == D("-4.00")  # incl. §6.4 commission (T004)


def test_gross_pnl_direction_and_exit_mid_costs():
    rising = dataclasses.replace(
        _fl_a(), exit=LegInput(mid_price=D("110"), spread_bps=D("20"), slippage_bps=D("5"))
    )
    long_ledger = calculate_trade(rising)
    assert long_ledger.gross_pnl == D("100")  # +1 * 10 * 1 * (110 - 100)
    # Exit costs are charged on the exit mid (110), entry costs on 100.
    assert long_ledger.exit_ledger.spread_cost == D("1.10")
    assert long_ledger.exit_ledger.slippage_cost == D("0.55")
    assert long_ledger.entry_ledger.spread_cost == D("1.00")
    assert long_ledger.exit_ledger.fill_price == D("109.835")

    short_ledger = calculate_trade(dataclasses.replace(rising, side=Side.SHORT))
    assert short_ledger.gross_pnl == D("-100")
    assert short_ledger.entry_ledger.fill_price == D("99.85")
    assert short_ledger.exit_ledger.fill_price == D("110.165")


def test_multiplier_scales_gross_and_costs():
    trade = dataclasses.replace(
        _fl_a(),
        multiplier=D("2"),
        exit=LegInput(mid_price=D("110"), spread_bps=D("20"), slippage_bps=D("5")),
    )
    ledger = calculate_trade(trade)
    assert ledger.gross_pnl == D("200")
    assert ledger.entry_ledger.spread_cost == D("2.00")
    # friction_bps denominator is the entry notional incl. multiplier.
    assert ledger.friction_bps == ledger.total_friction / D("2000") * D("10000")


def test_compare_spread_conventions_side_by_side():
    comparison = compare_spread_conventions(_fl_a(), fee_fn=_half_unit_fee)
    assert comparison.trade_id == "FL-A"
    assert comparison.quote_width.spread_convention is SpreadConvention.QUOTE_WIDTH
    assert comparison.per_fill_adverse.spread_convention is SpreadConvention.PER_FILL_ADVERSE
    assert comparison.quote_width.entry_ledger.fill_price == D("100.15")
    assert comparison.per_fill_adverse.entry_ledger.fill_price == D("100.25")
    assert comparison.quote_width.total_friction == D("4.00")
    assert comparison.per_fill_adverse.total_friction == D("6.00")
    assert comparison.friction_delta == D("2.00")


def test_compare_from_per_fill_input_gives_same_pair():
    comparison = compare_spread_conventions(parse_trade(_load("FL-C.json")))
    assert comparison.quote_width.total_friction == D("4.00")
    assert comparison.per_fill_adverse.total_friction == D("6.00")
    assert comparison.friction_delta == D("2.00")


def _sample_trades():
    base = _fl_a()
    return [
        base,
        parse_trade(_load("FL-B.json")),
        parse_trade(_load("FL-C.json")),
        dataclasses.replace(base, exit=LegInput(D("90"), D("30"), D("7"))),
        dataclasses.replace(
            base,
            side=Side.SHORT,
            quantity=D("3.5"),
            multiplier=D("5"),
            entry=LegInput(D("250.25"), D("12"), D("3")),
            exit=LegInput(D("240"), D("18"), D("9")),
        ),
        dataclasses.replace(
            base,
            entry=LegInput(D("0.5"), D("100"), D("50")),
            exit=LegInput(D("0.75"), D("80"), D("40")),
        ),
    ]


@pytest.mark.parametrize("trade", _sample_trades(), ids=lambda t: t.trade_id + "-" + t.side.value)
def test_conservation_and_component_sum(trade):
    ledger = calculate_trade(trade, fee_fn=_half_unit_fee)
    assert ledger.gross_pnl - ledger.net_pnl == ledger.total_friction
    components = _price_side_friction(ledger) + (
        ledger.entry_ledger.commission + ledger.exit_ledger.commission
    )
    assert ledger.total_friction == components
    for leg in (ledger.entry_ledger, ledger.exit_ledger):
        assert leg.spread_cost >= 0
        assert leg.slippage_cost >= 0
        assert leg.rounding_cost >= 0
        assert leg.fill_price > 0


def test_ledger_numeric_fields_are_decimal():
    ledger = calculate_trade(_fl_a())
    values = [ledger.gross_pnl, ledger.total_friction, ledger.net_pnl, ledger.friction_bps]
    for leg in (ledger.entry_ledger, ledger.exit_ledger):
        values += [
            leg.mid_price, leg.spread_per_fill_bps, leg.spread_cost,
            leg.slippage_cost, leg.rounding_cost, leg.fill_price, leg.commission,
        ]
    assert all(isinstance(v, Decimal) for v in values)


def test_stop_ledger_filled_by_t005():
    # §6.6 landed in P050-T005: FL-D-stop (ENTRY_MID, 1%) fills the stop
    # ledger; full stop assertions live in test_stops.py.
    trade = parse_trade(_load("FL-D-stop.json"))
    ledger = calculate_trade(trade)
    assert ledger.stop_ledger is not None
    assert ledger.stop_ledger.stop_trigger_mid == D("99.00")
    assert ledger.stop_ledger.exit_fill_price == D("98.8515")
    assert calculate_trade(_fl_a()).stop_ledger is None  # no stop rule


def test_invalid_trade_rejected_by_calculate():
    bad = dataclasses.replace(_fl_a(), quantity=D("0"))
    with pytest.raises(InvalidInputError):
        calculate_trade(bad)


def test_calculate_batch_aggregates_rows():
    trades = [parse_trade(_load("FL-A.json")), parse_trade(_load("FL-B.json"))]
    report = calculate_batch(trades, fee_fn=_half_unit_fee)
    assert report.schema == "frictionledger.report/v1"
    assert report.trade_count == 2
    assert report.totals.gross_pnl == D("0")
    assert report.totals.total_friction == D("8.00")
    assert report.totals.net_pnl == D("-8.00")
    assert report.totals.gross_pnl - report.totals.net_pnl == report.totals.total_friction
    assert [row.trade_id for row in report.rows] == ["FL-A", "FL-B"]
