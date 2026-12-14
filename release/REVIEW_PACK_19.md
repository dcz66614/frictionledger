# REVIEW_PACK_19.md — P050 FrictionLedger T011 review pack 19/22

## FILE: tests/unit/test_ledger.py LINES 1-238 FILE_SHA256 ce37897048a4de3bcd54d090f5579828802339756e33de398eb9065051106a05 FILE_BYTES 9614

```text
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
```

## FILE: tests/unit/test_precision.py LINES 1-290 FILE_SHA256 3932bb4f3a0bdd66d7e740ba94ac0700cc839c69a65669f0f4c38a97e6ceac6d FILE_BYTES 10556

```text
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
```

## FILE: tests/unit/test_prices.py LINES 1-191 FILE_SHA256 8d025440ad5924d4163d1927bdaa076bf03ac9c10d4304d3f85ed993d02379d4 FILE_BYTES 7680

```text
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
```

## FILE: tests/unit/test_rounding.py LINES 1-209 FILE_SHA256 97e635c09cb42b47e783c8accc42c9ef9444934fc9f512bfe18bf8d1e552bc73 FILE_BYTES 7733

```text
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
```
