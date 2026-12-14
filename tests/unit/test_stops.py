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
