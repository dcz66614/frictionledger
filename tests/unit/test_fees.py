"""P050-T004 commission tests.

Anchored to PROJECT_BOOK §6.4: per-leg
``raw_fee = fixed + per_unit*q + notional_rate*(q*M*fill)`` and
``fee = round_currency(max(minimum, raw_fee), currency_decimals, HALF_UP)``.
Entry and exit are charged once each under their own schedule, and each
leg's minimum binds independently. The §8.1 full-table assertions live
in test_fla_full.py.
"""

import dataclasses
import json
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.core.fees import calculate_fee, raw_fee, round_currency
from frictionledger.core.ledger import calculate_trade
from frictionledger.models import CommissionSchedule
from frictionledger.validation import InvalidInputError, parse_trade

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"

D = Decimal


def _schedule(fixed="0", per_unit="0", notional="0", minimum="0") -> CommissionSchedule:
    return CommissionSchedule(
        fixed_per_order=D(fixed),
        per_unit=D(per_unit),
        notional_rate=D(notional),
        minimum=D(minimum),
    )


def _fl_a():
    return parse_trade(json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8")))


# --- §6.4 components -----------------------------------------------------


def test_fixed_only_charged_once_per_leg():
    fee = calculate_fee(_schedule(fixed="1.25"), D("10"), D("1"), D("100"), 2)
    assert fee == D("1.25")


def test_per_unit_scales_with_quantity():
    fee = calculate_fee(_schedule(per_unit="0.07"), D("10"), D("1"), D("100"), 2)
    assert fee == D("0.70")


def test_notional_rate_on_fill_notional():
    # §8.1 FL-A leg: 0.0005 * (10 * 1 * 100.15) = 0.50075 -> 0.50.
    fee = calculate_fee(_schedule(notional="0.0005"), D("10"), D("1"), D("100.15"), 2)
    assert fee == D("0.50")
    # Exit leg: 0.0005 * (10 * 1 * 99.85) = 0.49925 -> 0.50.
    fee = calculate_fee(_schedule(notional="0.0005"), D("10"), D("1"), D("99.85"), 2)
    assert fee == D("0.50")


def test_notional_includes_multiplier():
    fee = calculate_fee(_schedule(notional="0.001"), D("10"), D("2"), D("100"), 2)
    assert fee == D("2.00")  # 0.001 * (10 * 2 * 100)


def test_all_components_combine():
    schedule = _schedule(fixed="0.30", per_unit="0.02", notional="0.001")
    # raw = 0.30 + 0.02*10 + 0.001*(10*1*100) = 0.30 + 0.20 + 1.00
    assert raw_fee(schedule, D("10"), D("1"), D("100")) == D("1.50")
    assert calculate_fee(schedule, D("10"), D("1"), D("100"), 2) == D("1.50")


def test_zero_schedule_is_free():
    assert calculate_fee(_schedule(), D("10"), D("1"), D("100"), 2) == D("0.00")


# --- minimum (§6.4: per leg, applied before currency rounding) -----------


def test_minimum_binds_when_raw_below_it():
    fee = calculate_fee(_schedule(fixed="0.10", minimum="0.75"), D("10"), D("1"), D("100"), 2)
    assert fee == D("0.75")


def test_minimum_ignored_when_raw_above_it():
    fee = calculate_fee(_schedule(fixed="2.00", minimum="0.75"), D("10"), D("1"), D("100"), 2)
    assert fee == D("2.00")


def test_minimum_equal_to_raw():
    fee = calculate_fee(_schedule(fixed="0.75", minimum="0.75"), D("10"), D("1"), D("100"), 2)
    assert fee == D("0.75")


def test_minimum_applied_before_currency_rounding():
    # max(minimum, raw) first, then HALF_UP: 0.005 -> 0.01, 0.004 -> 0.00.
    assert calculate_fee(_schedule(minimum="0.005"), D("1"), D("1"), D("100"), 2) == D("0.01")
    assert calculate_fee(_schedule(minimum="0.004"), D("1"), D("1"), D("100"), 2) == D("0.00")


def test_minimum_binds_independently_per_leg():
    trade = dataclasses.replace(
        _fl_a(),
        commission_entry=_schedule(fixed="0.10", minimum="0.90"),
        commission_exit=_schedule(fixed="2.00", minimum="0.90"),
    )
    ledger = calculate_trade(trade)
    assert ledger.entry_ledger.commission == D("0.90")  # minimum binds
    assert ledger.exit_ledger.commission == D("2.00")  # raw above minimum


# --- currency rounding: ROUND_HALF_UP (§6.4) -----------------------------


@pytest.mark.parametrize(
    ("amount", "decimals", "expected"),
    [
        ("0.005", 2, "0.01"),  # exact half rounds up
        ("0.004", 2, "0.00"),
        ("0.015", 2, "0.02"),
        ("2.675", 2, "2.68"),  # Decimal-string boundary (binary would give 2.67)
        ("2.665", 2, "2.67"),  # HALF_UP, not HALF_EVEN (which gives 2.66)
        ("2.5", 0, "3"),
        ("3.5", 0, "4"),
        ("0.000000005", 8, "0.00000001"),
        ("1.234567891", 8, "1.23456789"),
        ("10", 2, "10.00"),
    ],
)
def test_round_currency_half_up(amount, decimals, expected):
    assert round_currency(D(amount), decimals) == D(expected)


def test_fee_rounding_uses_half_up_at_half_cent():
    assert calculate_fee(_schedule(fixed="0.005"), D("1"), D("1"), D("100"), 2) == D("0.01")
    assert calculate_fee(_schedule(fixed="2.675"), D("1"), D("1"), D("100"), 2) == D("2.68")


def test_currency_decimals_zero_and_eight():
    assert calculate_fee(_schedule(fixed="2.5"), D("1"), D("1"), D("100"), 0) == D("3")
    assert calculate_fee(_schedule(fixed="0.000000005"), D("1"), D("1"), D("100"), 8) == D("0.00000001")


# --- bilateral: entry and exit each charged once (§6.4) ------------------


def test_entry_and_exit_use_their_own_schedules():
    trade = dataclasses.replace(
        _fl_a(),
        commission_entry=_schedule(fixed="1.00"),
        commission_exit=_schedule(per_unit="0.05", notional="0.0005"),
    )
    ledger = calculate_trade(trade)
    assert ledger.entry_ledger.commission == D("1.00")
    # exit: 0.05*10 + 0.0005*(10*1*99.85) = 0.50 + 0.49925 = 0.99925 -> 1.00
    assert ledger.exit_ledger.commission == D("1.00")
    # price-side friction 3.00 + commissions 2.00
    assert ledger.total_friction == D("5.00")
    assert ledger.net_pnl == D("-5.00")


def test_fixed_fee_not_doubled_within_a_leg():
    # A fixed_per_order is charged once per leg: two legs -> 2x, never more.
    trade = dataclasses.replace(
        _fl_a(),
        commission_entry=_schedule(fixed="0.40"),
        commission_exit=_schedule(fixed="0.40"),
    )
    ledger = calculate_trade(trade)
    assert ledger.entry_ledger.commission + ledger.exit_ledger.commission == D("0.80")


def test_commission_uses_rounded_fill_price():
    # With tick rounding the notional base is the final (rounded) fill.
    trade = dataclasses.replace(
        _fl_a(),
        tick_size=D("0.25"),
        commission_entry=_schedule(notional="0.01"),
        commission_exit=_schedule(notional="0.01"),
    )
    ledger = calculate_trade(trade)
    assert ledger.entry_ledger.fill_price == D("100.25")  # 100.15 ceiling to 0.25 tick
    assert ledger.exit_ledger.fill_price == D("99.75")  # 99.85 floor to 0.25 tick
    assert ledger.entry_ledger.commission == D("10.03")  # 0.01*10*100.25 = 10.025 -> 10.03
    assert ledger.exit_ledger.commission == D("9.98")  # 0.01*10*99.75 = 9.975 -> 9.98


# --- defensive rejection (§6.4: no negative rates / rebates) -------------


@pytest.mark.parametrize("field", ["fixed_per_order", "per_unit", "notional_rate", "minimum"])
def test_negative_schedule_field_rejected(field):
    schedule = dataclasses.replace(_schedule(), **{field: D("-0.01")})
    with pytest.raises(InvalidInputError):
        calculate_fee(schedule, D("10"), D("1"), D("100"), 2)


@pytest.mark.parametrize("decimals", [-1, 9])
def test_currency_decimals_out_of_range_rejected(decimals):
    with pytest.raises(InvalidInputError):
        calculate_fee(_schedule(fixed="1"), D("10"), D("1"), D("100"), decimals)


def test_non_positive_leg_inputs_rejected():
    with pytest.raises(InvalidInputError):
        calculate_fee(_schedule(fixed="1"), D("0"), D("1"), D("100"), 2)
    with pytest.raises(InvalidInputError):
        calculate_fee(_schedule(fixed="1"), D("10"), D("0"), D("100"), 2)
    with pytest.raises(InvalidInputError):
        calculate_fee(_schedule(fixed="1"), D("10"), D("1"), D("0"), 2)


def test_fee_result_is_decimal():
    fee = calculate_fee(_schedule(notional="0.0005"), D("10"), D("1"), D("100.15"), 2)
    assert isinstance(fee, Decimal)
