# REVIEW_PACK_18.md — P050 FrictionLedger T011 review pack 18/22

## FILE: tests/unit/test_fix_t011_6789.py LINES 1-531 FILE_SHA256 2be4a242281fd0cf47d29db39d9d9a82705d0a37f3b352c49ed6505070db6b46 FILE_BYTES 18735

```text
"""FIX-T011-6..9 regression tests (re-review findings F01/R01/R02/R03/F09/F13).

- FIX-6 (F01+R01): graph-sized precision covers intermediate product
  tops and cross-scale sums; component reconciliation is asserted.
- FIX-7 (R02): UI percent<->fraction conversion is a pure exponent
  shift, exact at 29+ digits, end to end.
- FIX-8 (R03): validation cache + integer-pair fill check equivalence
  (the benchmark gate itself is scripts/benchmark_10k.py).
- FIX-9 (F09 residual): parser and published schemas agree lexically.
- F13 residual: dual-export rename phase is transactional.

Exactness is checked with Fraction wherever an identity is under
test, so the tests cannot be fooled by the ambient Decimal context.
"""

from __future__ import annotations

import json
import re
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from frictionledger import cli
from frictionledger.core.ledger import calculate_batch, calculate_trade
from frictionledger.core.prices import trade_required_precision
from frictionledger.io import json_io
from frictionledger.models import (
    CommissionSchedule,
    LegInput,
    Side,
    SpreadConvention,
    StopAnchor,
    StopRule,
    TradeInput,
)
from frictionledger.validation import (
    InvalidInputError,
    parse_decimal,
    parse_output_decimal,
    parse_trade,
    validate_trade,
)

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"
sys.path.insert(0, str(ROOT / "ui"))
sys.path.insert(0, str(ROOT / "tests" / "oracle"))

import components as ui  # noqa: E402
import parity_lib  # noqa: E402

D = Decimal


def fla(**overrides) -> dict:
    trade = json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8"))
    trade.update(overrides)
    return trade


def _comm(fixed: str = "0", notional: str = "0") -> dict:
    return {
        "fixed_per_order": fixed,
        "per_unit": "0",
        "notional_rate": notional,
        "minimum": "0",
    }


def _components(ledger) -> list[Decimal]:
    e, x = ledger.entry_ledger, ledger.exit_ledger
    return [
        e.spread_cost,
        x.spread_cost,
        e.slippage_cost,
        x.slippage_cost,
        e.rounding_cost,
        x.rounding_cost,
        e.commission,
        x.commission,
    ]


def _assert_exact_ledger(ledger) -> None:
    component_sum = sum(Fraction(c) for c in _components(ledger))
    assert component_sum == Fraction(ledger.total_friction)
    assert Fraction(ledger.gross_pnl) - Fraction(ledger.net_pnl) == Fraction(
        ledger.total_friction
    )


# --- FIX-6 / F01: huge product meets a micro fixed fee --------------------


def test_fix6_f01_reproduction_input_exact():
    trade = fla(
        quantity="1e40",
        multiplier="1e40",
        entry={"mid_price": "1e40", "spread_bps": "0", "slippage_bps": "0"},
        exit={"mid_price": "2e40", "spread_bps": "0", "slippage_bps": "0"},
        commission_entry=_comm("0.01"),
        commission_exit=_comm("0"),
    )
    parsed = parse_trade(trade)
    # Exact net needs 123 significant digits; the graph precision must
    # cover the intermediate product top (120) minus the fee exponent.
    assert trade_required_precision(parsed) >= 123
    ledger = calculate_trade(parsed)
    assert ledger.gross_pnl == D("1e120")
    assert ledger.total_friction == D("0.01")
    assert Fraction(ledger.net_pnl) == Fraction(10) ** 120 - Fraction(1, 100)
    _assert_exact_ledger(ledger)


def test_fix6_f01_cli_no_traceback(tmp_path, capsys):
    trade = fla(
        quantity="1e40",
        multiplier="1e40",
        entry={"mid_price": "1e40", "spread_bps": "0", "slippage_bps": "0"},
        exit={"mid_price": "2e40", "spread_bps": "0", "slippage_bps": "0"},
        commission_entry=_comm("0.01"),
        commission_exit=_comm("0"),
    )
    path = tmp_path / "f01.json"
    path.write_text(json.dumps(trade), encoding="utf-8")
    assert cli.main(["calculate", str(path)]) == 0
    captured = capsys.readouterr()
    assert "gross_pnl=1" + "0" * 120 in captured.out
    assert "Traceback" not in captured.err


def test_fix6_cli_internal_error_structured(monkeypatch, tmp_path, capsys):
    path = tmp_path / "trade.json"
    path.write_text(json.dumps(fla()), encoding="utf-8")

    def boom(trades):
        raise RuntimeError("internal error: conservation violated (§6.5)")

    monkeypatch.setattr(cli, "calculate_batch", boom)
    assert cli.main(["calculate", str(path)]) == 2
    captured = capsys.readouterr()
    assert "INTERNAL_ERROR: calculation:" in captured.err
    assert "Traceback" not in captured.err


# --- FIX-6 / R01: silent component loss ------------------------------------


def test_fix6_r01_reproduction_input_reconciles():
    trade = fla(
        quantity="1e40",
        multiplier="1e40",
        entry={"mid_price": "1e40", "spread_bps": "20", "slippage_bps": "5"},
        exit={"mid_price": "1e40", "spread_bps": "20", "slippage_bps": "5"},
        commission_entry=_comm("0.01"),
        commission_exit=_comm("0"),
    )
    ledger = calculate_trade(parse_trade(trade))
    assert ledger.entry_ledger.commission == D("0.01")
    assert Fraction(ledger.total_friction) == 3 * Fraction(10) ** 117 + Fraction(1, 100)
    _assert_exact_ledger(ledger)
    report = calculate_batch([parse_trade(trade)])
    assert "component sum == total_friction verified exactly" in report.validation_summary


@pytest.mark.parametrize("k", range(5, 51))
def test_fix6_cross_scale_sweep_all_exact(k):
    v = f"1e{k}"
    trade = fla(
        quantity=v,
        multiplier=v,
        entry={"mid_price": v, "spread_bps": "20", "slippage_bps": "5"},
        exit={"mid_price": v, "spread_bps": "20", "slippage_bps": "5"},
        commission_entry=_comm("0.01"),
        commission_exit=_comm("0"),
    )
    _assert_exact_ledger(calculate_trade(parse_trade(trade)))


def test_fix6_extreme_shapes_match_fraction_oracle():
    cases = [
        # F01 shape.
        fla(
            quantity="1e40", multiplier="1e40",
            entry={"mid_price": "1e40", "spread_bps": "0", "slippage_bps": "0"},
            exit={"mid_price": "2e40", "spread_bps": "0", "slippage_bps": "0"},
            commission_entry=_comm("0.01"), commission_exit=_comm("0"),
        ),
        # R01 shape.
        fla(
            quantity="1e40", multiplier="1e40",
            entry={"mid_price": "1e40", "spread_bps": "20", "slippage_bps": "5"},
            exit={"mid_price": "1e40", "spread_bps": "20", "slippage_bps": "5"},
            commission_entry=_comm("0.01"), commission_exit=_comm("0"),
        ),
        # k=50 with tick rounding, SHORT, and a stop: products, tick
        # multiples and the stop graph all at cross scale.
        fla(
            side="SHORT", quantity="1e50", multiplier="1e50",
            entry={"mid_price": "1e50", "spread_bps": "20", "slippage_bps": "5"},
            exit={"mid_price": "9e49", "spread_bps": "20", "slippage_bps": "5"},
            commission_entry=_comm("0.01"), commission_exit=_comm("0.02"),
            tick_size="1e45",
            stop={"loss_pct": "0.01", "anchor": "ENTRY_FILL"},
        ),
        # Tiny scales: micro prices with a comparatively huge fee.
        fla(
            quantity="1e-30", multiplier="1e-30",
            entry={"mid_price": "1e-30", "spread_bps": "20", "slippage_bps": "5"},
            exit={"mid_price": "2e-30", "spread_bps": "20", "slippage_bps": "5"},
            commission_entry=_comm("100"), commission_exit=_comm("0"),
        ),
    ]
    for case in cases:
        errors, _worst = parity_lib.compare_case(case)
        assert errors == [], errors
        _assert_exact_ledger(calculate_trade(parse_trade(case)))


# --- FIX-7 / R02: UI percent conversion ------------------------------------


@pytest.mark.parametrize(
    "percent",
    [
        "1.00000000000000000000000000001",
        "0.123456789012345678901234567890123456789",
        "49.99999999999999999999999999999999999999999999999",
        "1",
        "0.5",
        "50",
    ],
)
def test_fix7_percent_roundtrip_preserves_digits(percent):
    fraction_str = ui.percent_to_fraction_str(percent)
    assert Fraction(D(fraction_str)) == Fraction(D(percent)) / 100
    assert ui.fraction_to_percent_str(D(fraction_str)) == percent


def test_fix7_fraction_to_percent_preserves_digits():
    fraction = D("0.0100000000000000000000000000001")
    assert ui.fraction_to_percent_str(fraction) == "1.00000000000000000000000000001"


def test_fix7_ui_stop_matches_direct_core():
    percent = "1.00000000000000000000000000001"
    base = dict(
        quantity="10",
        multiplier="1",
        entry={"mid_price": "100", "spread_bps": "0", "slippage_bps": "0"},
        exit={"mid_price": "100", "spread_bps": "0", "slippage_bps": "0"},
        commission_entry=_comm(),
        commission_exit=_comm(),
        tick_size="1",
    )
    direct = calculate_trade(
        parse_trade(fla(**base, stop={"loss_pct": "0.0100000000000000000000000000001", "anchor": "ENTRY_MID"}))
    ).stop_ledger
    via_ui = calculate_trade(
        parse_trade(fla(**base, stop={"loss_pct": ui.percent_to_fraction_str(percent), "anchor": "ENTRY_MID"}))
    ).stop_ledger
    assert via_ui.stop_trigger_mid == direct.stop_trigger_mid
    assert via_ui.exit_fill_price == direct.exit_fill_price
    assert via_ui.net_pnl_at_stop == direct.net_pnl_at_stop
    assert direct.exit_fill_price == D("98")


# --- FIX-8: validation cache soundness + fill-check equivalence ------------


def _programmatic_trade(**overrides) -> TradeInput:
    fields = dict(
        trade_id="PROG",
        currency="USD",
        side=Side.LONG,
        quantity=D("10"),
        multiplier=D("1"),
        tick_size=D("0"),
        currency_decimals=2,
        spread_convention=SpreadConvention.QUOTE_WIDTH,
        entry=LegInput(D("100"), D("20"), D("5")),
        exit=LegInput(D("100"), D("20"), D("5")),
        commission_entry=CommissionSchedule(D("0"), D("0"), D("0"), D("0")),
        commission_exit=CommissionSchedule(D("0"), D("0"), D("0"), D("0")),
        stop=None,
    )
    fields.update(overrides)
    return TradeInput(**fields)


def test_fix8_validation_cache_revalidates_replaced_trade():
    import dataclasses

    trade = _programmatic_trade()
    validate_trade(trade)
    validate_trade(trade)  # cache hit: still passes
    # Exit leg of a LONG is a SELL: spread 30000 (h=15000, a=1.5)
    # drives its raw fill non-positive.
    bad = dataclasses.replace(
        trade, exit=LegInput(D("100"), D("30000"), D("0"))
    )
    with pytest.raises(InvalidInputError):
        validate_trade(bad)


def test_fix8_validation_cache_is_representation_sensitive():
    # Equal values, different Decimal representations: the exponent
    # floor (-150) rejects only the trailing-zero-heavy form, and the
    # cache must not let the accepted form's success leak across.
    normal = _programmatic_trade(quantity=D("1.5E-100"))
    heavy = _programmatic_trade(
        quantity=Decimal((0, (1, 5) + (0,) * 58, -159))
    )
    assert normal.quantity == heavy.quantity
    validate_trade(normal)
    with pytest.raises(InvalidInputError) as excinfo:
        validate_trade(heavy)
    assert "exponent" in excinfo.value.reason


def _fraction_reference_accepts(trade: TradeInput) -> bool:
    """Old Fraction-based final-fill check, as an equivalence oracle."""

    def formed(mid, spread_bps, slippage_bps, u):
        spread = Fraction(spread_bps)
        h = spread / 2 if trade.spread_convention is SpreadConvention.QUOTE_WIDTH else spread
        adverse = (h + Fraction(slippage_bps)) / 10000
        raw = mid * (1 + u * adverse)
        if raw <= 0:
            return None
        fill = raw
        if trade.tick_size > 0:
            tick = Fraction(trade.tick_size)
            units = raw / tick
            count = -((-units.numerator) // units.denominator) if u == 1 else units.numerator // units.denominator
            fill = count * tick
            if fill <= 0:
                return None
        return fill

    fills = {}
    for name, leg, u in (
        ("entry", trade.entry, trade.side.d),
        ("exit", trade.exit, -trade.side.d),
    ):
        fill = formed(Fraction(leg.mid_price), leg.spread_bps, leg.slippage_bps, u)
        if fill is None:
            return False
        fills[name] = fill
    if trade.stop is not None:
        anchor = (
            Fraction(trade.entry.mid_price)
            if trade.stop.anchor is StopAnchor.ENTRY_MID
            else fills["entry"]
        )
        trigger = anchor * (1 - trade.side.d * Fraction(trade.stop.loss_pct))
        if trigger <= 0:
            return False
        if formed(trigger, trade.exit.spread_bps, trade.exit.slippage_bps, -trade.side.d) is None:
            return False
    return True


def test_fix8_fill_check_matches_fraction_reference():
    import random

    rng = random.Random(20261214)
    checked = 0
    for _ in range(400):
        def leg() -> LegInput:
            return LegInput(
                D(rng.choice(["0.001", "1", "99.99", "100", "123.456", "1e10", "3.333333333333333333333"])),
                D(rng.choice(["0", "20", "9999", "10000", "20000", "30000", "0.5", "19999.5"])),
                D(rng.choice(["0", "5", "9990", "1", "0.25"])),
            )

        stop = None
        if rng.random() < 0.5:
            stop = StopRule(
                D(rng.choice(["0", "0.01", "0.5", "0.499999999999999999999"])),
                rng.choice([StopAnchor.ENTRY_MID, StopAnchor.ENTRY_FILL]),
            )
        trade = _programmatic_trade(
            side=rng.choice([Side.LONG, Side.SHORT]),
            spread_convention=rng.choice(
                [SpreadConvention.QUOTE_WIDTH, SpreadConvention.PER_FILL_ADVERSE]
            ),
            entry=leg(),
            exit=leg(),
            tick_size=D(rng.choice(["0", "0.01", "1", "100", "101", "0.333333333333333333"])),
            stop=stop,
        )
        try:
            validate_trade(trade)
            accepted = True
        except InvalidInputError:
            accepted = False
        assert accepted == _fraction_reference_accepts(trade), trade
        checked += 1
    assert checked == 400


# --- FIX-9 / F09: lexical alignment ----------------------------------------


def _schema_patterns(name: str) -> set[str]:
    patterns: set[str] = set()

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "pattern":
                    patterns.add(value)
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(json.loads((EXAMPLES / "schema" / name).read_text(encoding="utf-8")))
    return patterns


_LEXICAL_SAMPLES = [
    "10", " 10 ", " 10", "10 ", "10\n", "1e0001", "1e001", "1e01", "1e00",
    "1e0", "1e10", "1e100", "1E+10", "1e-10", "+10", "007", "10.0", "0.10",
    "-0", "10.", ".5", "", "1e", "1e+", "--1", "1.2.3", "abc",
]


def test_fix9_all_schema_patterns_identical():
    patterns = (
        _schema_patterns("trade.schema.json")
        | _schema_patterns("batch.schema.json")
        | _schema_patterns("report.schema.json")
    )
    assert len(patterns) == 1, patterns


@pytest.mark.parametrize("sample", _LEXICAL_SAMPLES)
def test_fix9_parser_and_schema_agree(sample):
    pattern = _schema_patterns("trade.schema.json").pop()
    schema_accepts = re.search(pattern, sample) is not None
    try:
        parse_decimal(sample, "quantity")
        parser_accepts = True
    except InvalidInputError:
        parser_accepts = False
    assert parser_accepts == schema_accepts, sample


@pytest.mark.parametrize("sample", _LEXICAL_SAMPLES)
def test_fix9_output_parser_and_report_schema_agree(sample):
    pattern = _schema_patterns("report.schema.json").pop()
    schema_accepts = re.search(pattern, sample) is not None
    try:
        parse_output_decimal(sample, "rows[0].gross_pnl")
        parser_accepts = True
    except InvalidInputError:
        parser_accepts = False
    assert parser_accepts == schema_accepts, sample


def test_fix9_trade_document_level():
    for bad in (" 10 ", "1e0001", "1e01"):
        with pytest.raises(InvalidInputError):
            parse_trade(fla(quantity=bad))
    parse_trade(fla(quantity="1e1"))
    parse_trade(fla(quantity="1e0"))


# --- F13 residual: rename-phase transaction ---------------------------------


def test_f13_rename_failure_rolls_back(tmp_path, monkeypatch):
    first = tmp_path / "ledger.csv"
    second = tmp_path / "report.json"
    first.write_text("old-csv", encoding="utf-8")
    second.write_text("old-json", encoding="utf-8")
    real_replace = json_io.os.replace

    def failing_replace(src, dst):
        # Fail only the install rename of the second output (its temp
        # file onto the target); backup and rollback renames proceed.
        if Path(dst) == second and str(src).endswith(".tmp"):
            raise OSError("simulated rename failure")
        return real_replace(src, dst)

    monkeypatch.setattr(json_io.os, "replace", failing_replace)
    with pytest.raises(OSError):
        json_io.atomic_write_many([(first, "new-csv"), (second, "new-json")])
    assert first.read_text(encoding="utf-8") == "old-csv"
    assert second.read_text(encoding="utf-8") == "old-json"
    leftovers = [p.name for p in tmp_path.iterdir() if p.name not in {"ledger.csv", "report.json"}]
    assert leftovers == []


def test_f13_rename_failure_removes_new_files(tmp_path, monkeypatch):
    first = tmp_path / "ledger.csv"
    second = tmp_path / "report.json"
    real_replace = json_io.os.replace

    def failing_replace(src, dst):
        if Path(dst) == second and str(src).endswith(".tmp"):
            raise OSError("simulated rename failure")
        return real_replace(src, dst)

    monkeypatch.setattr(json_io.os, "replace", failing_replace)
    with pytest.raises(OSError):
        json_io.atomic_write_many([(first, "new-csv"), (second, "new-json")])
    assert not first.exists()
    assert not second.exists()
    assert list(tmp_path.iterdir()) == []


def test_f13_successful_export_leaves_no_backups(tmp_path):
    first = tmp_path / "ledger.csv"
    second = tmp_path / "report.json"
    first.write_text("old-csv", encoding="utf-8")
    json_io.atomic_write_many([(first, "new-csv"), (second, "new-json")])
    assert first.read_text(encoding="utf-8") == "new-csv"
    assert second.read_text(encoding="utf-8") == "new-json"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ledger.csv", "report.json"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
```

## FILE: tests/unit/test_fla_full.py LINES 1-108 FILE_SHA256 261546982c1035833adcab1052479b6ea602dd09971f42dcea18534ec2dfe4a7 FILE_BYTES 5010

```text
"""P050-T004 full-value assertions against PROJECT_BOOK §8.1/§8.2.

T003 asserted the §8.1 table through an injected fee stand-in because
commission was still a zero placeholder. T004 lands the real §6.4 fee
and §6.2 tick rounding, so these tests assert the complete table
through the default ``calculate_trade`` path (no injection): FL-A
commission 0.50 per leg, total friction 4.00, net -4.00, 40 bps;
PER_FILL_ADVERSE friction 6.00, net -6.00.
"""

import json
from decimal import Decimal
from pathlib import Path

from frictionledger.core.ledger import calculate_trade, compare_spread_conventions
from frictionledger.validation import parse_trade

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"
GOLDEN = ROOT / "tests" / "golden"

D = Decimal


def _trade(name: str):
    return parse_trade(json.loads((EXAMPLES / name).read_text(encoding="utf-8")))


def test_fl_a_full_table_section_8_1_default_path():
    ledger = calculate_trade(_trade("FL-A.json"))
    # Entry leg (§8.1 table).
    assert ledger.entry_ledger.mid_price == D("100")
    assert ledger.entry_ledger.spread_per_fill_bps == D("10")
    assert ledger.entry_ledger.fill_price == D("100.15")
    assert ledger.entry_ledger.spread_cost == D("1.00")
    assert ledger.entry_ledger.slippage_cost == D("0.50")
    assert ledger.entry_ledger.rounding_cost == D("0")
    assert ledger.entry_ledger.commission == D("0.50")
    # Exit leg (§8.1 table).
    assert ledger.exit_ledger.mid_price == D("100")
    assert ledger.exit_ledger.spread_per_fill_bps == D("10")
    assert ledger.exit_ledger.fill_price == D("99.85")
    assert ledger.exit_ledger.spread_cost == D("1.00")
    assert ledger.exit_ledger.slippage_cost == D("0.50")
    assert ledger.exit_ledger.rounding_cost == D("0")
    assert ledger.exit_ledger.commission == D("0.50")
    # Totals (§8.1 table).
    assert ledger.entry_ledger.commission + ledger.exit_ledger.commission == D("1.00")
    assert ledger.gross_pnl == D("0.00")
    assert ledger.total_friction == D("4.00")
    assert ledger.net_pnl == D("-4.00")
    assert ledger.friction_bps == D("40")
    assert ledger.gross_pnl - ledger.net_pnl == ledger.total_friction


def test_fl_a_matches_golden_expected_values():
    golden = json.loads((GOLDEN / "FL-A.json").read_text(encoding="utf-8"))
    expected = golden["expected"]
    ledger = calculate_trade(_trade("FL-A.json"))
    assert ledger.entry_ledger.fill_price == D(expected["entry_fill"])
    assert ledger.exit_ledger.fill_price == D(expected["exit_fill"])
    assert ledger.entry_ledger.spread_per_fill_bps == D(expected["spread_per_fill_bps"])
    assert ledger.entry_ledger.spread_cost == D(expected["entry_spread_cost"])
    assert ledger.exit_ledger.spread_cost == D(expected["exit_spread_cost"])
    assert ledger.entry_ledger.slippage_cost == D(expected["entry_slippage_cost"])
    assert ledger.exit_ledger.slippage_cost == D(expected["exit_slippage_cost"])
    assert ledger.entry_ledger.commission == D(expected["entry_commission"])
    assert ledger.exit_ledger.commission == D(expected["exit_commission"])
    assert ledger.gross_pnl == D(expected["gross_pnl"])
    assert ledger.total_friction == D(expected["total_friction"])
    assert ledger.net_pnl == D(expected["net_pnl"])
    assert ledger.friction_bps == D(expected["friction_bps"])


def test_per_fill_adverse_full_table_section_8_2_default_path():
    ledger = calculate_trade(_trade("FL-C.json"))
    assert ledger.entry_ledger.fill_price == D("100.25")
    assert ledger.exit_ledger.fill_price == D("99.75")
    assert ledger.entry_ledger.spread_cost + ledger.exit_ledger.spread_cost == D("4.00")
    assert ledger.entry_ledger.slippage_cost + ledger.exit_ledger.slippage_cost == D("1.00")
    assert ledger.entry_ledger.commission == D("0.50")
    assert ledger.exit_ledger.commission == D("0.50")
    assert ledger.entry_ledger.commission + ledger.exit_ledger.commission == D("1.00")
    assert ledger.gross_pnl == D("0.00")
    assert ledger.total_friction == D("6.00")
    assert ledger.net_pnl == D("-6.00")
    assert ledger.friction_bps == D("60")


def test_convention_comparison_default_path():
    comparison = compare_spread_conventions(_trade("FL-A.json"))
    assert comparison.quote_width.total_friction == D("4.00")
    assert comparison.quote_width.net_pnl == D("-4.00")
    assert comparison.per_fill_adverse.total_friction == D("6.00")
    assert comparison.per_fill_adverse.net_pnl == D("-6.00")
    assert comparison.friction_delta == D("2.00")


def test_fl_b_short_full_table_default_path():
    ledger = calculate_trade(_trade("FL-B.json"))
    assert ledger.entry_ledger.fill_price == D("99.85")
    assert ledger.exit_ledger.fill_price == D("100.15")
    assert ledger.entry_ledger.commission == D("0.50")
    assert ledger.exit_ledger.commission == D("0.50")
    assert ledger.gross_pnl == D("0.00")
    assert ledger.total_friction == D("4.00")
    assert ledger.net_pnl == D("-4.00")
    assert ledger.friction_bps == D("40")
```

## FILE: tests/unit/test_io.py LINES 1-375 FILE_SHA256 cf0e5bc9d1eb15f0c120f3c17a1f0a6492be85ba311ea0c5b669ddbc7f7a3b46 FILE_BYTES 14083

```text
"""I/O tests for FrictionLedger (P050-T006): JSON load/export, CSV, limits.

Anchored to PROJECT_BOOK §7.2/§7.3/§9.3 and the §8.1 FL-A expected ledger.
Expected numbers below are the book's published values, not re-derivations
from the implementation under test.
"""

from __future__ import annotations

import csv
import dataclasses
import hashlib
import io
import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.io.csv_export import CSV_HEADER, export_ledger_csv, ledger_csv_text
from frictionledger.io.json_io import (
    CALCULATION_VERSION,
    MAX_FILE_BYTES,
    calculate_batch,
    decimal_str,
    export_report_json,
    load_batch_json,
    load_report_json,
    load_trade_json,
    parse_report,
    report_to_dict,
)
from frictionledger.models import MAX_BATCH_TRADES, SCHEMA_REPORT
from frictionledger.validation import InvalidInputError, parse_batch

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"
DECIMAL_PATTERN = re.compile(r"^-?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?$")


def _fla_dict() -> dict:
    return json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8"))


def _write_json(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# --- decimal rendering -------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("4.00"), "4"),
        (Decimal("-4.00"), "-4"),
        (Decimal("0.500"), "0.5"),
        (Decimal("100.1500"), "100.15"),
        (Decimal("-0.00"), "0"),
        (Decimal("0"), "0"),
        (Decimal("1E+2"), "100"),
        (Decimal("0.0005"), "0.0005"),
        (Decimal("99.1485"), "99.1485"),
    ],
)
def test_decimal_str_normalization(value: Decimal, expected: str) -> None:
    assert decimal_str(value) == expected
    assert DECIMAL_PATTERN.match(expected)


def test_decimal_str_rejects_float() -> None:
    with pytest.raises(TypeError):
        decimal_str(1.5)  # type: ignore[arg-type]


# --- FL-A round-trip (§8.1) ----------------------------------------------------


def test_fla_round_trip(tmp_path: Path) -> None:
    trade = load_trade_json(EXAMPLES / "FL-A.json")
    assert trade.trade_id == "FL-A"

    report = calculate_batch([trade])
    out = tmp_path / "FL-A.report.json"
    export_report_json(report, out)

    raw = json.loads(out.read_text(encoding="utf-8"))
    assert raw["schema"] == SCHEMA_REPORT == "frictionledger.report/v1"
    assert raw["trade_count"] == 1
    assert f"calculation_version={CALCULATION_VERSION}" in raw["validation_summary"]

    row = raw["rows"][0]
    assert row["trade_id"] == "FL-A"
    assert row["spread_convention"] == "QUOTE_WIDTH"
    assert "stop_ledger" not in row
    # §8.1 published ledger (flat market, QUOTE_WIDTH 20 bps, slippage 5 bps).
    assert Decimal(row["gross_pnl"]) == Decimal("0.00")
    assert Decimal(row["total_friction"]) == Decimal("4.00")
    assert Decimal(row["net_pnl"]) == Decimal("-4.00")
    assert Decimal(row["friction_bps"]) == Decimal("40")
    assert Decimal(row["entry_ledger"]["fill_price"]) == Decimal("100.15")
    assert Decimal(row["exit_ledger"]["fill_price"]) == Decimal("99.85")
    assert Decimal(row["entry_ledger"]["spread_per_fill_bps"]) == Decimal("10")
    assert Decimal(row["entry_ledger"]["spread_cost"]) == Decimal("1.00")
    assert Decimal(row["entry_ledger"]["slippage_cost"]) == Decimal("0.50")
    assert Decimal(row["entry_ledger"]["commission"]) == Decimal("0.50")
    assert Decimal(row["exit_ledger"]["commission"]) == Decimal("0.50")
    assert Decimal(raw["totals"]["net_pnl"]) == Decimal("-4.00")

    reloaded = load_report_json(out)
    assert reloaded == report
    assert reloaded.rows[0].net_pnl == report.rows[0].net_pnl
    assert reloaded.rows[0].entry_ledger.fill_price == Decimal("100.15")


def test_report_shape_matches_frozen_schema() -> None:
    schema = json.loads(
        (EXAMPLES / "schema" / "report.schema.json").read_text(encoding="utf-8")
    )
    report = calculate_batch([load_trade_json(EXAMPLES / "FL-D-stop.json")])
    data = report_to_dict(report)

    assert set(data) == set(schema["required"])
    assert data["schema"] == schema["properties"]["schema"]["const"]
    row_schema = schema["properties"]["rows"]["items"]
    row = data["rows"][0]
    assert set(row) <= set(row_schema["properties"])
    assert set(row_schema["required"]) <= set(row)
    for leg_name in ("entry_ledger", "exit_ledger"):
        assert set(row[leg_name]) == set(row_schema["properties"][leg_name]["required"])
    assert set(row["stop_ledger"]) == set(
        row_schema["properties"]["stop_ledger"]["required"]
    )

    def walk(value: object) -> None:
        assert not isinstance(value, float), "JSON float leaked into report"
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str) and value[:1].isdigit():
            assert DECIMAL_PATTERN.match(value) or value.startswith("calculation_version")

    walk(data)


def test_stop_round_trip_keeps_trigger_and_fill_separate(tmp_path: Path) -> None:
    report = calculate_batch([load_trade_json(EXAMPLES / "FL-D-stop.json")])
    out = tmp_path / "stop.report.json"
    export_report_json(report, out)
    reloaded = load_report_json(out)
    stop = reloaded.rows[0].stop_ledger
    assert stop is not None
    # §8.3: ENTRY_MID trigger reference is 99.00, distinct from the exit fill.
    assert stop.stop_trigger_mid == Decimal("99.00")
    assert stop.exit_fill_price != stop.stop_trigger_mid
    assert stop.net_pnl_at_stop < Decimal("-10")  # worse than the bare -1%


def test_parse_report_rejects_float_and_bad_schema(tmp_path: Path) -> None:
    report = calculate_batch([load_trade_json(EXAMPLES / "FL-A.json")])
    data = report_to_dict(report)

    floated = json.loads(json.dumps(data))
    floated["rows"][0]["net_pnl"] = -4.0
    with pytest.raises(InvalidInputError) as excinfo:
        parse_report(floated)
    assert excinfo.value.field == "rows[0].net_pnl"

    wrong_schema = json.loads(json.dumps(data))
    wrong_schema["schema"] = "frictionledger.report/v2"
    with pytest.raises(InvalidInputError) as excinfo:
        parse_report(wrong_schema)
    assert excinfo.value.field == "schema"

    extra = json.loads(json.dumps(data))
    extra["surprise"] = "x"
    with pytest.raises(InvalidInputError):
        parse_report(extra)


# --- input rejection -----------------------------------------------------------


def test_float_input_rejected_with_field_path(tmp_path: Path) -> None:
    data = _fla_dict()
    data["quantity"] = 10.5  # JSON float: never authoritative (§7.2)
    path = _write_json(tmp_path / "float.json", data)
    with pytest.raises(InvalidInputError) as excinfo:
        load_trade_json(path)
    assert excinfo.value.field == "quantity"

    data = _fla_dict()
    data["entry"]["mid_price"] = 100.0
    path = _write_json(tmp_path / "float2.json", data)
    with pytest.raises(InvalidInputError) as excinfo:
        load_trade_json(path)
    assert excinfo.value.field == "entry.mid_price"


def test_missing_and_malformed_files_rejected(tmp_path: Path) -> None:
    with pytest.raises(InvalidInputError):
        load_trade_json(tmp_path / "does-not-exist.json")

    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(InvalidInputError) as excinfo:
        load_trade_json(bad)
    assert "not valid JSON" in str(excinfo.value)

    dup = tmp_path / "dup.json"
    dup.write_text('{"schema": "a", "schema": "b"}', encoding="utf-8")
    with pytest.raises(InvalidInputError) as excinfo:
        load_trade_json(dup)
    assert "duplicate JSON key" in str(excinfo.value)


def test_oversize_file_rejected(tmp_path: Path) -> None:
    path = tmp_path / "big.json"
    path.write_bytes(b" " * (MAX_FILE_BYTES + 1) + b"{}")
    with pytest.raises(InvalidInputError) as excinfo:
        load_trade_json(path)
    assert excinfo.value.field == "file"
    assert "2 MiB" in str(excinfo.value)

    with pytest.raises(InvalidInputError):
        load_batch_json(path)


def test_batch_over_10000_rejected(tmp_path: Path) -> None:
    template = _fla_dict()
    trades = [
        {**template, "trade_id": f"T-{index}"}
        for index in range(MAX_BATCH_TRADES + 1)
    ]
    # In-memory: the count limit itself fires (§7.2).
    with pytest.raises(InvalidInputError) as excinfo:
        parse_batch({"schema": "frictionledger.batch/v1", "trades": trades})
    assert excinfo.value.field == "trades"
    assert "10000" in str(excinfo.value)

    # Via a file: rejected as well (the 2 MiB cap fires first at this size,
    # which is the same non-zero-exit outcome the CLI must produce).
    path = tmp_path / "batch-10001.json"
    path.write_text(
        json.dumps(
            {"schema": "frictionledger.batch/v1", "trades": trades},
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    with pytest.raises(InvalidInputError) as excinfo:
        load_batch_json(path)
    assert "limit" in str(excinfo.value)

    # Programmatic batches are capped too.
    one = load_trade_json(EXAMPLES / "FL-A.json")
    many = [dataclasses.replace(one, trade_id=f"T-{i}") for i in range(MAX_BATCH_TRADES + 1)]
    with pytest.raises(InvalidInputError) as excinfo:
        calculate_batch(many)
    assert excinfo.value.field == "trades"


def test_batch_exactly_10000_accepted_by_parser() -> None:
    template = _fla_dict()
    trades = [{**template, "trade_id": f"T-{i}"} for i in range(MAX_BATCH_TRADES)]
    parsed = parse_batch({"schema": "frictionledger.batch/v1", "trades": trades})
    assert len(parsed) == MAX_BATCH_TRADES


def test_batch_schema_mismatch_rejected(tmp_path: Path) -> None:
    path = _write_json(
        tmp_path / "batch.json", {"schema": "frictionledger.batch/v2", "trades": []}
    )
    with pytest.raises(InvalidInputError) as excinfo:
        load_batch_json(path)
    assert excinfo.value.field == "schema"


# --- batch-100 totals ------------------------------------------------------------


def test_batch_100_totals_equal_row_sums() -> None:
    trades = load_batch_json(EXAMPLES / "batch-100.json")
    assert len(trades) == 100
    report = calculate_batch(trades)
    assert report.trade_count == 100
    assert report.schema == SCHEMA_REPORT

    gross = sum((row.gross_pnl for row in report.rows), Decimal(0))
    friction = sum((row.total_friction for row in report.rows), Decimal(0))
    net = sum((row.net_pnl for row in report.rows), Decimal(0))
    assert report.totals.gross_pnl == gross
    assert report.totals.total_friction == friction
    assert report.totals.net_pnl == net
    assert gross - net == friction
    for row in report.rows:
        assert row.gross_pnl - row.net_pnl == row.total_friction  # §6.5
        assert row.trade_id  # preserved verbatim (§7.2)


# --- CSV export ------------------------------------------------------------------


def test_csv_header_and_row_count() -> None:
    report = calculate_batch(load_batch_json(EXAMPLES / "batch-100.json"))
    text = ledger_csv_text(report)
    lines = text.splitlines()
    assert lines[0] == ",".join(CSV_HEADER)
    assert len(lines) == 1 + 2 * 100

    rows = list(csv.DictReader(io.StringIO(text)))
    assert [row["leg"] for row in rows[:2]] == ["entry", "exit"]
    assert rows[0]["trade_id"] == rows[1]["trade_id"] == report.rows[0].trade_id
    for row in rows:
        for column in CSV_HEADER[3:10]:
            assert DECIMAL_PATTERN.match(row[column]), (column, row[column])
        assert row["spread_convention"] in ("QUOTE_WIDTH", "PER_FILL_ADVERSE")
        assert row["order_side"] in ("BUY", "SELL")


def test_csv_fla_values_and_file_round_trip(tmp_path: Path) -> None:
    report = calculate_batch([load_trade_json(EXAMPLES / "FL-A.json")])
    out = tmp_path / "ledger.csv"
    export_ledger_csv(report, out)
    rows = list(csv.DictReader(io.StringIO(out.read_text(encoding="utf-8"))))
    assert len(rows) == 2
    entry, exit_row = rows
    assert entry["leg"] == "entry" and entry["order_side"] == "BUY"
    assert Decimal(entry["fill_price"]) == Decimal("100.15")
    assert Decimal(entry["spread_cost"]) == Decimal("1")
    assert Decimal(entry["slippage_cost"]) == Decimal("0.5")
    assert Decimal(entry["rounding_cost"]) == Decimal("0")
    assert Decimal(entry["commission"]) == Decimal("0.5")
    assert exit_row["leg"] == "exit" and exit_row["order_side"] == "SELL"
    assert Decimal(exit_row["fill_price"]) == Decimal("99.85")
    assert entry["spread_convention"] == "QUOTE_WIDTH"


# --- determinism / atomic writes -------------------------------------------------


def test_repeat_export_hash_stable(tmp_path: Path) -> None:
    """20 repeats here for speed; T010 runs the full 100 (V12)."""
    report = calculate_batch(load_batch_json(EXAMPLES / "batch-100.json"))
    digests = set()
    for index in range(20):
        out = tmp_path / f"report-{index}.json"
        export_report_json(report, out)
        digests.add(hashlib.sha256(out.read_bytes()).hexdigest())
    assert len(digests) == 1

    csv_digests = set()
    for index in range(20):
        out = tmp_path / f"ledger-{index}.csv"
        export_ledger_csv(report, out)
        csv_digests.add(hashlib.sha256(out.read_bytes()).hexdigest())
    assert len(csv_digests) == 1


def test_atomic_write_creates_dirs_and_leaves_no_temp(tmp_path: Path) -> None:
    report = calculate_batch([load_trade_json(EXAMPLES / "FL-A.json")])
    out = tmp_path / "nested" / "deep" / "report.json"
    export_report_json(report, out)
    assert out.is_file()
    assert list(out.parent.glob("*.tmp")) == []

    first = out.read_bytes()
    export_report_json(report, out)  # overwrite in place
    assert out.read_bytes() == first
    assert list(out.parent.glob("*.tmp")) == []
```
