"""P050-T003 price-formation tests.

Anchored to PROJECT_BOOK §6.1-§6.3 and §8.1/§8.2. Tick rounding itself
is T004; here only the rounding hook contract is exercised.
"""

import re
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.core.prices import (
    adverse_rate,
    compute_leg_price,
    order_side_for,
    raw_fill_price,
    slippage_cost,
    spread_cost,
    spread_per_fill_bps,
)
from frictionledger.models import LegInput, OrderSide, Side, SpreadConvention
from frictionledger.validation import InvalidInputError

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "src" / "frictionledger" / "core"

D = Decimal
FL_A_LEG = LegInput(mid_price=D("100"), spread_bps=D("20"), slippage_bps=D("5"))


def test_spread_per_fill_quote_width_halves_input():
    assert spread_per_fill_bps(SpreadConvention.QUOTE_WIDTH, D("20")) == D("10")
    assert spread_per_fill_bps(SpreadConvention.QUOTE_WIDTH, D("15")) == D("7.5")
    assert spread_per_fill_bps(SpreadConvention.QUOTE_WIDTH, D("0")) == D("0")


def test_spread_per_fill_per_fill_adverse_charges_full_input():
    assert spread_per_fill_bps(SpreadConvention.PER_FILL_ADVERSE, D("20")) == D("20")
    assert spread_per_fill_bps(SpreadConvention.PER_FILL_ADVERSE, D("0")) == D("0")


def test_spread_per_fill_rejects_negative_input():
    with pytest.raises(InvalidInputError):
        spread_per_fill_bps(SpreadConvention.QUOTE_WIDTH, D("-1"))


def test_adverse_rate_combines_spread_and_slippage():
    assert adverse_rate(D("10"), D("5")) == D("0.0015")
    assert adverse_rate(D("0"), D("0")) == D("0")


def test_order_side_entry_is_d_exit_is_minus_d():
    assert order_side_for(Side.LONG, entry=True) is OrderSide.BUY
    assert order_side_for(Side.LONG, entry=False) is OrderSide.SELL
    assert order_side_for(Side.SHORT, entry=True) is OrderSide.SELL
    assert order_side_for(Side.SHORT, entry=False) is OrderSide.BUY


def test_raw_fill_buy_above_mid_sell_below_mid():
    assert raw_fill_price(D("100"), OrderSide.BUY, D("0.0015")) == D("100.15")
    assert raw_fill_price(D("100"), OrderSide.SELL, D("0.0015")) == D("99.85")


def test_cost_formulas_use_leg_mid_and_bps():
    # q=10, M=1, mid=100: 10 bps -> 1.00; 5 bps -> 0.50 (§8.1).
    assert spread_cost(D("10"), D("1"), D("100"), D("10")) == D("1.00")
    assert slippage_cost(D("10"), D("1"), D("100"), D("5")) == D("0.50")
    # Multiplier and a different mid scale linearly.
    assert spread_cost(D("10"), D("2"), D("110"), D("10")) == D("2.20")


def test_fl_a_entry_leg_quote_width():
    leg = compute_leg_price(FL_A_LEG, SpreadConvention.QUOTE_WIDTH, OrderSide.BUY, D("10"), D("1"))
    assert leg.spread_per_fill_bps == D("10")
    assert leg.adverse_rate == D("0.0015")
    assert leg.raw_fill_price == D("100.15")
    assert leg.fill_price == D("100.15")
    assert leg.spread_cost == D("1.00")
    assert leg.slippage_cost == D("0.50")
    assert leg.rounding_cost == D("0")


def test_fl_a_exit_leg_quote_width():
    leg = compute_leg_price(FL_A_LEG, SpreadConvention.QUOTE_WIDTH, OrderSide.SELL, D("10"), D("1"))
    assert leg.fill_price == D("99.85")
    assert leg.spread_cost == D("1.00")
    assert leg.slippage_cost == D("0.50")


def test_per_fill_adverse_leg_charges_full_spread():
    entry = compute_leg_price(FL_A_LEG, SpreadConvention.PER_FILL_ADVERSE, OrderSide.BUY, D("10"), D("1"))
    exit_leg = compute_leg_price(FL_A_LEG, SpreadConvention.PER_FILL_ADVERSE, OrderSide.SELL, D("10"), D("1"))
    assert entry.spread_per_fill_bps == D("20")
    assert entry.fill_price == D("100.25")
    assert exit_leg.fill_price == D("99.75")
    assert entry.spread_cost + exit_leg.spread_cost == D("4.00")
    assert entry.slippage_cost + exit_leg.slippage_cost == D("1.00")


@pytest.mark.parametrize(
    "side,entry_above,exit_above",
    [(Side.LONG, True, False), (Side.SHORT, False, True)],
)
def test_fill_direction_signs(side, entry_above, exit_above):
    entry = compute_leg_price(FL_A_LEG, SpreadConvention.QUOTE_WIDTH, order_side_for(side, entry=True), D("10"), D("1"))
    exit_leg = compute_leg_price(FL_A_LEG, SpreadConvention.QUOTE_WIDTH, order_side_for(side, entry=False), D("10"), D("1"))
    assert (entry.fill_price > entry.mid_price) is entry_above
    assert (exit_leg.fill_price > exit_leg.mid_price) is exit_above


def test_zero_costs_fill_equals_mid():
    leg_input = LegInput(mid_price=D("100"), spread_bps=D("0"), slippage_bps=D("0"))
    leg = compute_leg_price(leg_input, SpreadConvention.QUOTE_WIDTH, OrderSide.SELL, D("10"), D("1"))
    assert leg.fill_price == D("100")
    assert leg.spread_cost == D("0")
    assert leg.slippage_cost == D("0")


def test_non_positive_fill_raises_invalid_input():
    # SELL with adverse rate >= 1 would drive the fill to <= 0 (§6.2).
    leg_input = LegInput(mid_price=D("100"), spread_bps=D("0"), slippage_bps=D("10000"))
    with pytest.raises(InvalidInputError):
        compute_leg_price(leg_input, SpreadConvention.PER_FILL_ADVERSE, OrderSide.SELL, D("10"), D("1"))
    leg_input = LegInput(mid_price=D("100"), spread_bps=D("0"), slippage_bps=D("15000"))
    with pytest.raises(InvalidInputError):
        compute_leg_price(leg_input, SpreadConvention.PER_FILL_ADVERSE, OrderSide.SELL, D("10"), D("1"))


def test_rounding_hook_books_separate_cost():
    # T004 hook contract: adverse +0.01 on a BUY costs q*M*0.01 = 0.10.
    def adverse_cent(raw_fill, order_side, tick_size):
        return raw_fill + D("0.01") if order_side is OrderSide.BUY else raw_fill - D("0.01")

    buy = compute_leg_price(
        FL_A_LEG, SpreadConvention.QUOTE_WIDTH, OrderSide.BUY, D("10"), D("1"),
        tick_size=D("0.01"), rounding=adverse_cent,
    )
    assert buy.fill_price == D("100.16")
    assert buy.rounding_cost == D("0.10")
    assert buy.spread_cost == D("1.00")  # rounding never hides in spread (§6.3)

    sell = compute_leg_price(
        FL_A_LEG, SpreadConvention.QUOTE_WIDTH, OrderSide.SELL, D("10"), D("1"),
        tick_size=D("0.01"), rounding=adverse_cent,
    )
    assert sell.fill_price == D("99.84")
    assert sell.rounding_cost == D("0.10")


def test_rounding_hook_ignored_when_tick_size_zero():
    def explode(raw_fill, order_side, tick_size):  # pragma: no cover - must not run
        raise AssertionError("hook must not run when tick_size is 0")

    leg = compute_leg_price(
        FL_A_LEG, SpreadConvention.QUOTE_WIDTH, OrderSide.BUY, D("10"), D("1"),
        tick_size=D("0"), rounding=explode,
    )
    assert leg.fill_price == leg.raw_fill_price
    assert leg.rounding_cost == D("0")


def test_favourable_rounding_hook_rejected():
    def favourable(raw_fill, order_side, tick_size):
        return raw_fill - D("0.01")  # BUY below raw fill: negative cost

    with pytest.raises(ValueError):
        compute_leg_price(
            FL_A_LEG, SpreadConvention.QUOTE_WIDTH, OrderSide.BUY, D("10"), D("1"),
            tick_size=D("0.01"), rounding=favourable,
        )


def test_leg_price_fields_are_decimal():
    leg = compute_leg_price(FL_A_LEG, SpreadConvention.QUOTE_WIDTH, OrderSide.BUY, D("10"), D("1"))
    for value in (
        leg.mid_price, leg.spread_per_fill_bps, leg.adverse_rate,
        leg.raw_fill_price, leg.fill_price, leg.spread_cost,
        leg.slippage_cost, leg.rounding_cost,
    ):
        assert isinstance(value, Decimal)


def test_core_sources_have_no_float_calls():
    pattern = re.compile(r"\bfloat\s*\(")
    offenders = [
        path.name
        for path in sorted(CORE.glob("*.py"))
        if pattern.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == [], f"core modules must not call float(): {offenders}"
