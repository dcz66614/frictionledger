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
