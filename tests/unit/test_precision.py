"""FIX-T011-1 regression tests: Decimal precision engineering (F01-F04).

Each test reproduces one T011 review finding against the fixed core:

- F01: the §6.5 conservation identity ``gross_pnl - net_pnl ==
  total_friction`` holds *exactly* for wide inputs, and the batch
  ``validation_summary`` states it only as a measured result.
- F02: tick selection uses the unrounded ``raw_fill``; a raw fill a
  hair above a tick rounds to the next tick, one exactly on a tick
  stays, one a hair below the next tick still rounds up to it.
- F03: the fee's single HALF_UP rounding sees the exact ``raw_fee``;
  a raw fee a hair below ``x.xx5`` rounds down, exactly ``x.xx5``
  rounds up.
- F04: legitimate large fees (1e26 / 1e60 scale) quantize and
  calculate instead of raising ``decimal.InvalidOperation``; the CLI
  converts any escaping Decimal exception into a structured
  ``INVALID_INPUT`` line with a non-zero exit, never a traceback.

Exactness is checked with ``Fraction`` (context-free) wherever the
identity itself is under test, so the test cannot be fooled by the
ambient Decimal context the way the original 28-digit core was.
"""

from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

import pytest

from frictionledger import cli
from frictionledger.core.fees import calculate_fee, raw_fee, round_currency
from frictionledger.core.ledger import calculate_batch, calculate_trade
from frictionledger.models import CommissionSchedule
from frictionledger.validation import parse_trade

D = Decimal
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def fla(**overrides) -> dict:
    trade = json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8"))
    trade.update(overrides)
    return trade


def exact_conservation(ledger) -> bool:
    return Fraction(ledger.gross_pnl) - Fraction(ledger.net_pnl) == Fraction(
        ledger.total_friction
    )


# --- F01: conservation identity is exact, summary is measured -------------


def test_f01_conservation_exact_for_wide_inputs():
    trade = fla(
        quantity="1.23456789",
        multiplier="1.23456789",
        entry={
            "mid_price": "123.45678901",
            "spread_bps": "1.23456789",
            "slippage_bps": "5",
        },
    )
    ledger = calculate_trade(parse_trade(trade))
    assert exact_conservation(ledger)


def test_f01_batch_summary_reports_measured_conservation():
    trade = fla(
        quantity="1.23456789",
        multiplier="1.23456789",
        entry={
            "mid_price": "123.45678901",
            "spread_bps": "1.23456789",
            "slippage_bps": "5",
        },
    )
    report = calculate_batch([parse_trade(trade)])
    assert "verified exactly" in report.validation_summary
    assert exact_conservation(report.rows[0])
    totals = report.totals
    assert Fraction(totals.gross_pnl) - Fraction(totals.net_pnl) == Fraction(
        totals.total_friction
    )


def test_f01_conservation_exact_across_scales():
    cases = [
        # 29+ significant digits in the mid price.
        fla(entry={"mid_price": "100.00000000000000000000000001",
                   "spread_bps": "3.141592653589793238462643383",
                   "slippage_bps": "2.718281828459045235360287471"}),
        # Large magnitude mixed with small fractions.
        fla(quantity="123456789.987654321", multiplier="0.000000001",
            entry={"mid_price": "987654321.123456789",
                   "spread_bps": "17.5", "slippage_bps": "0.25"}),
        # Tiny prices, many fractional digits.
        fla(entry={"mid_price": "0.0000000001234567890123456789",
                   "spread_bps": "9999.999999999999999999999999",
                   "slippage_bps": "0"}),
    ]
    for trade in cases:
        ledger = calculate_trade(parse_trade(trade))
        assert exact_conservation(ledger)


def test_fla_golden_values_unchanged():
    ledger = calculate_trade(parse_trade(fla()))
    assert ledger.total_friction == D("4.00")
    assert ledger.net_pnl == D("-4.00")
    assert ledger.friction_bps == D("40")


# --- F02: tick selection on the unrounded raw fill ------------------------


def _entry_fill(mid_price: str, side: str = "LONG"):
    trade = fla(
        side=side,
        entry={"mid_price": mid_price, "spread_bps": "0", "slippage_bps": "0"},
        tick_size="0.01",
    )
    return calculate_trade(parse_trade(trade)).entry_ledger


def test_f02_raw_fill_a_hair_above_tick_rounds_up():
    # 29 significant digits: the old 28-digit context rounded this raw
    # fill down onto the 100.00 tick; exactly, it is above it.
    leg = _entry_fill("100.00000000000000000000000001")
    assert leg.fill_price == D("100.01")
    expected_cost = 10 * (Fraction(10001, 100) - Fraction(D("100.00000000000000000000000001")))
    assert Fraction(leg.rounding_cost) == expected_cost


def test_f02_raw_fill_exactly_on_tick_stays():
    leg = _entry_fill("100.00")
    assert leg.fill_price == D("100.00")
    assert leg.rounding_cost == D("0")


def test_f02_raw_fill_a_hair_below_next_tick_rounds_up_to_it():
    leg = _entry_fill("100.00999999999999999999999999999")
    assert leg.fill_price == D("100.01")
    assert leg.rounding_cost > 0


def test_f02_sell_side_floors_from_unrounded_raw_fill():
    # SHORT entry is a SELL: a raw fill a hair above 100.00 floors to
    # 100.00 and books the hair as rounding cost (q=10 -> 1e-25).
    leg = _entry_fill("100.00000000000000000000000001", side="SHORT")
    assert leg.fill_price == D("100.00")
    assert Fraction(leg.rounding_cost) == Fraction(1, 10**25)


def test_f02_tick_rounding_at_large_scale():
    # Count of ticks has 63 digits; a fixed 50-digit product would
    # round the fill itself.
    trade = fla(
        entry={"mid_price": "1.0000000000000000000000000001e60",
               "spread_bps": "0", "slippage_bps": "0"},
        exit={"mid_price": "1e60", "spread_bps": "0", "slippage_bps": "0"},
        tick_size="0.01",
    )
    ledger = calculate_trade(parse_trade(trade))
    # Raw fill is 1e60 + 1e32, already a tick multiple (1e32 / 0.01 is
    # an integer), so the fill equals the raw fill exactly.
    assert ledger.entry_ledger.fill_price == D("1.0000000000000000000000000001e60")
    assert ledger.entry_ledger.rounding_cost == D("0")
    assert exact_conservation(ledger)


# --- F03: single HALF_UP rounding of the exact raw fee --------------------


def _schedule(**overrides) -> CommissionSchedule:
    fields = {
        "fixed_per_order": D("0"),
        "per_unit": D("0"),
        "notional_rate": D("0"),
        "minimum": D("0"),
    }
    fields.update(overrides)
    return CommissionSchedule(**fields)


def test_f03_raw_fee_a_hair_below_half_rounds_down():
    schedule = _schedule(fixed_per_order=D("0.0049999999999999999999999999999"))
    raw = raw_fee(schedule, D("10"), D("1"), D("100"))
    assert raw == D("0.0049999999999999999999999999999")
    assert calculate_fee(schedule, D("10"), D("1"), D("100"), 2) == D("0.00")


def test_f03_raw_fee_exactly_half_rounds_up():
    schedule = _schedule(fixed_per_order=D("0.005"))
    assert calculate_fee(schedule, D("10"), D("1"), D("100"), 2) == D("0.01")


def test_f03_product_raw_fee_on_the_boundary():
    # per_unit * q lands exactly on x.xx5 / a hair below it.
    on = _schedule(per_unit=D("0.0005"))
    assert raw_fee(on, D("10"), D("1"), D("100")) == D("0.005")
    assert calculate_fee(on, D("10"), D("1"), D("100"), 2) == D("0.01")
    below = _schedule(per_unit=D("0.00049999999999999999999999999999"))
    assert raw_fee(below, D("10"), D("1"), D("100")) == D(
        "0.0049999999999999999999999999999"
    )
    assert calculate_fee(below, D("10"), D("1"), D("100"), 2) == D("0.00")


def test_f03_round_currency_boundary_direct():
    assert round_currency(D("0.0049999999999999999999999999999"), 2) == D("0.00")
    assert round_currency(D("0.005"), 2) == D("0.01")
    assert round_currency(D("2.005"), 2) == D("2.01")
    assert round_currency(D("2.0049999999999999999999999999"), 2) == D("2.00")


# --- F04: large legitimate fees calculate; CLI stays structured -----------


def test_f04_round_currency_large_amounts():
    assert round_currency(D("1e26"), 2) == D("1e26")
    assert round_currency(D("1e60"), 2) == D("1e60")
    # HALF_UP carry across the integer-width boundary.
    assert round_currency(D("99999999999999999999999999.995"), 2) == D(
        "100000000000000000000000000.00"
    )
    assert round_currency(D("0.005"), 8) == D("0.00500000")


def test_f04_large_fixed_fee_calculates():
    trade = fla(
        commission_entry={
            "fixed_per_order": "1e26",
            "per_unit": "0",
            "notional_rate": "0.0005",
            "minimum": "0",
        }
    )
    ledger = calculate_trade(parse_trade(trade))
    # 1e26 fixed + 0.0005 * 10 * 1 * 100.15 (entry fill) = 1e26 +
    # 0.50075, quantized once to 100000000000000000000000000.50.
    assert ledger.entry_ledger.commission == D("100000000000000000000000000.50")
    assert exact_conservation(ledger)


def test_f04_huge_mid_prices_calculate():
    trade = fla(
        entry={"mid_price": "1e60", "spread_bps": "20", "slippage_bps": "5"},
        exit={"mid_price": "1e60", "spread_bps": "20", "slippage_bps": "5"},
    )
    ledger = calculate_trade(parse_trade(trade))
    assert ledger.total_friction == D("4e58")
    assert exact_conservation(ledger)


def test_f04_cli_calculates_huge_trade(tmp_path, capsys):
    path = tmp_path / "huge.json"
    path.write_text(
        json.dumps(
            fla(
                entry={"mid_price": "1e60", "spread_bps": "20", "slippage_bps": "5"},
                exit={"mid_price": "1e60", "spread_bps": "20", "slippage_bps": "5"},
            )
        ),
        encoding="utf-8",
    )
    assert cli.main(["calculate", str(path)]) == 0
    assert "total_friction=" in capsys.readouterr().out


def test_f04_cli_decimal_exception_is_structured(monkeypatch, tmp_path, capsys):
    path = tmp_path / "trade.json"
    path.write_text(json.dumps(fla()), encoding="utf-8")

    def boom(trades):
        raise InvalidOperation("simulated decimal failure")

    monkeypatch.setattr(cli, "calculate_batch", boom)
    assert cli.main(["calculate", str(path)]) == 2
    captured = capsys.readouterr()
    assert "INVALID_INPUT: calculation: decimal operation failed" in captured.err
    assert "Traceback" not in captured.err


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
