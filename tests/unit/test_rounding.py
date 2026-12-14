"""P050-T004 tick-rounding tests.

Anchored to PROJECT_BOOK §6.2 (BUY ceiling / SELL floor to tick,
tick_size=0 disables rounding) and §6.3 (rounding cost
``q*M*u*(fill-raw_fill)`` booked separately, never negative). Includes
the SHORT direction mapping (entry SELL floor, exit BUY ceiling) and
ledger-level proof that rounding cost is not hidden inside spread or
slippage.
"""

import dataclasses
import json
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.core.ledger import calculate_trade
from frictionledger.core.prices import compute_leg_price, order_side_for
from frictionledger.core.rounding import apply_tick_rounding, round_to_tick, rounding_cost
from frictionledger.models import LegInput, OrderSide, Side, SpreadConvention
from frictionledger.validation import InvalidInputError, parse_trade

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"

D = Decimal
BUY = OrderSide.BUY
SELL = OrderSide.SELL


def _fl_a():
    return parse_trade(json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8")))


# --- §6.2 direction rules -------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "tick", "expected"),
    [
        ("100.13", "0.05", "100.15"),
        ("100.151", "0.05", "100.20"),
        ("100.01", "0.25", "100.25"),
        ("0.001", "0.01", "0.01"),
        ("100.15", "0.03", "100.17"),  # non-terminating ratio: ceil(3338.33..)=3339
    ],
)
def test_buy_rounds_up_to_tick(raw, tick, expected):
    assert round_to_tick(D(raw), BUY, D(tick)) == D(expected)


@pytest.mark.parametrize(
    ("raw", "tick", "expected"),
    [
        ("100.13", "0.05", "100.10"),
        ("100.149", "0.05", "100.10"),
        ("100.24", "0.25", "100.00"),
        ("100.15", "0.03", "100.14"),  # floor(3338.33..)=3338
    ],
)
def test_sell_rounds_down_to_tick(raw, tick, expected):
    assert round_to_tick(D(raw), SELL, D(tick)) == D(expected)


@pytest.mark.parametrize("side", [BUY, SELL])
@pytest.mark.parametrize(
    ("raw", "tick"),
    [("100.15", "0.05"), ("99.99", "0.03"), ("100", "0.25"), ("0.07", "0.01"), ("1234.50", "0.5")],
)
def test_raw_fill_exactly_on_tick_is_unchanged(side, raw, tick):
    fill, unit_delta = apply_tick_rounding(D(raw), side, D(tick))
    assert fill == D(raw)
    assert unit_delta == D("0")


def test_tick_size_zero_disables_rounding():
    for side in (BUY, SELL):
        fill, unit_delta = apply_tick_rounding(D("100.137"), side, D("0"))
        assert fill == D("100.137")
        assert unit_delta == D("0")


def test_negative_tick_size_rejected():
    with pytest.raises(InvalidInputError):
        round_to_tick(D("100.13"), BUY, D("-0.05"))


def test_unit_delta_is_adverse_price_movement():
    fill, unit_delta = apply_tick_rounding(D("100.13"), BUY, D("0.05"))
    assert (fill, unit_delta) == (D("100.15"), D("0.02"))
    fill, unit_delta = apply_tick_rounding(D("100.13"), SELL, D("0.05"))
    assert (fill, unit_delta) == (D("100.10"), D("0.03"))


# --- §6.3 rounding cost ---------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "tick"),
    [("100.13", "0.05"), ("100.151", "0.05"), ("99.87", "0.05"), ("100.15", "0.03"), ("50.5", "1")],
)
@pytest.mark.parametrize("side", [BUY, SELL])
def test_rounding_cost_never_negative(side, raw, tick):
    fill, unit_delta = apply_tick_rounding(D(raw), side, D(tick))
    assert unit_delta >= 0
    cost = rounding_cost(D("10"), D("2"), side, fill, D(raw))
    assert cost == D("10") * D("2") * unit_delta
    assert cost >= 0


def test_rounding_cost_formula():
    # q*M*u*(fill-raw): BUY 10*1*+1*(100.15-100.13) = 0.20
    assert rounding_cost(D("10"), D("1"), BUY, D("100.15"), D("100.13")) == D("0.20")
    # SELL 10*1*-1*(99.85-99.87) = 0.20
    assert rounding_cost(D("10"), D("1"), SELL, D("99.85"), D("99.87")) == D("0.20")


# --- direction mapping incl. SHORT (§6.2: u_e=d, u_x=-d) ------------------


def test_order_side_mapping_long_and_short():
    assert order_side_for(Side.LONG, entry=True) is BUY
    assert order_side_for(Side.LONG, entry=False) is SELL
    assert order_side_for(Side.SHORT, entry=True) is SELL
    assert order_side_for(Side.SHORT, entry=False) is BUY


def _off_tick_trade(side: Side):
    """Mid 100, h=10bps, l=3bps -> raw fills 100.13 / 99.87 (off a 0.05 tick)."""
    leg = LegInput(mid_price=D("100"), spread_bps=D("20"), slippage_bps=D("3"))
    return dataclasses.replace(_fl_a(), side=side, entry=leg, exit=leg, tick_size=D("0.05"))


def test_long_entry_ceiling_exit_floor_at_ledger_level():
    ledger = calculate_trade(_off_tick_trade(Side.LONG))
    assert ledger.entry_ledger.order_side is BUY
    assert ledger.entry_ledger.fill_price == D("100.15")  # 100.13 ceiling
    assert ledger.exit_ledger.order_side is SELL
    assert ledger.exit_ledger.fill_price == D("99.85")  # 99.87 floor
    assert ledger.entry_ledger.rounding_cost == D("0.20")
    assert ledger.exit_ledger.rounding_cost == D("0.20")


def test_short_entry_floor_exit_ceiling_at_ledger_level():
    ledger = calculate_trade(_off_tick_trade(Side.SHORT))
    assert ledger.entry_ledger.order_side is SELL
    assert ledger.entry_ledger.fill_price == D("99.85")  # 99.87 floor
    assert ledger.exit_ledger.order_side is BUY
    assert ledger.exit_ledger.fill_price == D("100.15")  # 100.13 ceiling
    assert ledger.entry_ledger.rounding_cost == D("0.20")
    assert ledger.exit_ledger.rounding_cost == D("0.20")


def test_rounding_cost_not_hidden_in_spread_or_slippage():
    ledger = calculate_trade(_off_tick_trade(Side.LONG))
    for leg in (ledger.entry_ledger, ledger.exit_ledger):
        # Spread/slippage keep their §6.3 values; rounding is its own line.
        assert leg.spread_cost == D("1.00")
        assert leg.slippage_cost == D("0.30")
        assert leg.rounding_cost == D("0.20")
    # 2*(1.00+0.30+0.20) price-side + 2*0.50 commission (§6.4 on rounded fills)
    assert ledger.total_friction == D("4.00")
    assert ledger.net_pnl == D("-4.00")
    assert ledger.gross_pnl - ledger.net_pnl == ledger.total_friction


def test_no_tick_means_no_rounding_cost():
    ledger = calculate_trade(dataclasses.replace(_off_tick_trade(Side.LONG), tick_size=D("0")))
    assert ledger.entry_ledger.fill_price == D("100.13")
    assert ledger.exit_ledger.fill_price == D("99.87")
    assert ledger.entry_ledger.rounding_cost == D("0")
    assert ledger.exit_ledger.rounding_cost == D("0")


def test_fills_on_tick_accrue_no_rounding_cost():
    # FL-A raw fills 100.15/99.85 already sit on a 0.05 tick.
    ledger = calculate_trade(dataclasses.replace(_fl_a(), tick_size=D("0.05")))
    assert ledger.entry_ledger.fill_price == D("100.15")
    assert ledger.exit_ledger.fill_price == D("99.85")
    assert ledger.entry_ledger.rounding_cost == D("0")
    assert ledger.exit_ledger.rounding_cost == D("0")
    assert ledger.total_friction == D("4.00")


def test_sell_floor_to_zero_fill_is_invalid_input():
    # Tick larger than the price: SELL floors to 0, which §6.2 forbids.
    leg = LegInput(mid_price=D("100"), spread_bps=D("20"), slippage_bps=D("5"))
    with pytest.raises(InvalidInputError):
        compute_leg_price(
            leg,
            SpreadConvention.QUOTE_WIDTH,
            SELL,
            D("10"),
            D("1"),
            tick_size=D("200"),
            rounding=round_to_tick,
            field="exit",
        )


def test_buy_ceiling_with_oversized_tick():
    assert round_to_tick(D("99.87"), BUY, D("200")) == D("200")


def test_rounding_result_is_decimal():
    fill, unit_delta = apply_tick_rounding(D("100.13"), BUY, D("0.05"))
    assert isinstance(fill, Decimal)
    assert isinstance(unit_delta, Decimal)
